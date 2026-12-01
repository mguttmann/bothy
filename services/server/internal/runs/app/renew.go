// SPDX-License-Identifier: Apache-2.0

package app

import (
	"context"
	"encoding/json"

	"github.com/OWNER/bothy/services/server/internal/kernel/actor"
	"github.com/OWNER/bothy/services/server/internal/kernel/auditing"
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
	"github.com/OWNER/bothy/services/server/internal/runs"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/lifecycle"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/token"
	"github.com/OWNER/bothy/services/server/internal/runs/domain/trigger"
)

// stageRenewal is the audit stage of a renewal refused by the checks before a delivery.
const stageRenewal = "renewal"

// renewResult is what one attempt of the unit of work of a renewal returns: the grant, or a
// refusal that commits with the failed run (design note 4 d).
type renewResult struct {
	grant     runs.TokenGrant
	committed error
	handle    string
	reason    string
	// channel and agent name the run of a refused renewal (invocations_denied, M6-13).
	channel, agent ids.ID
}

// RenewToken implements runs.Lifecycle (renewInvocationToken, run.token.renew; 09 4.5.1, M2-09 design
// note 4) in one unit of work with the run row locked: step 1 verifies the token without its
// expiry, RenewVerdict runs steps 2 and 3, authorize decides run.token.renew on the verdict, step 4
// repeats the checks before a delivery for the starter with current permissions (a refusal fails
// the run, is audited and answers 403 agent_invocation_denied after the commit), step 5 issues a
// fresh token and replaces invocation_jti through the repository function of the delivery. No
// event and no audit entry on success (Audit denials).
func (s *Service) RenewToken(ctx context.Context, cmd runs.RenewToken) (runs.TokenGrant, error) {
	v, err := s.verifier()
	if err != nil {
		return runs.TokenGrant{}, err
	}
	box := s.tokens.Load()
	if s.d.Versions == nil || s.d.Audit == nil {
		return runs.TokenGrant{}, errs.New(errs.CodeInternalError, "runs: the renewal has no versions or audit")
	}
	a := caller(ctx)
	var res renewResult
	err = s.d.UoW.Do(ctx, func(ctx context.Context) error {
		var err error
		res, err = s.renewTx(ctx, a, cmd, v, box.issuer)
		return err
	})
	if err != nil {
		return runs.TokenGrant{}, err
	}
	if res.committed != nil {
		s.telemetry().Denied(context.WithoutCancel(ctx), res.handle, res.reason)
		s.measureDenied(res.channel, res.agent)
		return runs.TokenGrant{}, res.committed
	}
	return res.grant, nil
}

// renewTx is RenewToken inside its unit of work.
func (s *Service) renewTx(ctx context.Context, a actor.Actor, cmd runs.RenewToken, v TokenVerifier, issuer TokenIssuer) (renewResult, error) {
	row, found, err := s.d.Repo.LockRun(ctx, cmd.RunID)
	if err != nil {
		return renewResult{}, err
	}
	check := token.RenewCheck{Verdict: token.VerdictInvalid, Next: token.NextDeny}
	var c tokenClaims
	if found {
		var ok bool
		if c, ok, err = s.verifyToken(ctx, a, cmd.Token, row.ID, v); err != nil {
			return renewResult{}, err
		}
		if ok {
			check = token.RenewVerdict(token.Claims{JTI: c.jti, ExpiresAt: c.expiresAt}, tokenState(row))
		}
	}
	d, err := s.authorizeAgent(ctx, a, authorize.ActionRunTokenRenew, row, found, cmd.RunID, &authorize.TokenFacts{Verdict: authzVerdict(check.Verdict)})
	if err != nil {
		return renewResult{}, err
	}
	if !d.Allowed() {
		return renewResult{}, d.Err()
	}
	//exhaustive:ignore // Every other next step after an allow is an internal error (default, fail closed).
	switch check.Next {
	case token.NextAlreadyStarted:
		return renewResult{}, errs.New(errs.CodeAlreadyStarted, "the run has already started or ended")
	case token.NextTransition:
	default:
		return renewResult{}, errs.New(errs.CodeInternalError, "runs: run.token.renew allowed a token that is not valid")
	}
	return s.renewChecked(ctx, row, c, check.WasCurrent, issuer)
}

// renewChecked runs steps 4 and 5 for a current token of row.
func (s *Service) renewChecked(ctx context.Context, row RunRow, c tokenClaims, wasCurrent bool, issuer TokenIssuer) (renewResult, error) {
	in, err := renewalInput(row, c.claims)
	if err != nil {
		return renewResult{}, err
	}
	res := resolverFor(in.Type, row)
	if res == nil {
		return renewResult{}, errs.New(errs.CodeInternalError, "runs: no renewal for the trigger kind of this token yet")
	}
	tr, err := res(s, ctx, row, in)
	if err != nil {
		return renewResult{}, err
	}
	if tr.gone {
		// The interaction of the token no longer exists (its card was deleted, M2-15): the token
		// names a trigger that cannot be checked again, so it is not renewed.
		return renewResult{}, errs.New(errs.CodeInvocationTokenInvalid, "").WithReason("invalid")
	}
	facts, err := s.d.Agents.RunFacts(ctx, []ids.ID{row.AgentID})
	if err != nil {
		return renewResult{}, err
	}
	agent := facts[row.AgentID]
	info, err := s.d.Threads.Info(ctx, row.ThreadID)
	if err != nil {
		return renewResult{}, err
	}
	version, err := s.d.Versions.PermissionVersion(ctx)
	if err != nil {
		return renewResult{}, err
	}
	r := authorize.Resource{
		Kind: authorize.ResourceThread, ID: row.ThreadID, ChannelID: info.ChannelID, SpaceID: info.SpaceID, OwnerID: info.CreatedBy,
		Invoke: &authorize.InvokeFacts{AgentID: row.AgentID, TriggerOrigin: tr.origin, MentionsAgent: tr.mentions,
			ActiveRunAgentID: row.AgentID, NewThread: tr.newThread},
		Interaction: tr.facts,
	}
	d, err := s.d.Authorizer.Authorize(authorize.WithPermissionVersion(authorize.Filter(ctx), version), actor.Recheck(tr.person),
		authorize.ActionAgentInvoke, r)
	if err != nil {
		return renewResult{}, err
	}
	if !d.Allowed() {
		return s.refuseRenewal(ctx, row, info.ChannelID, in.Type, tr, string(d.Reason), agent.Status == agentActive, agent.Handle)
	}
	g, err := token.DeliveryGrant(token.DeliveryFacts{
		EventType: in.Type, RunTriggerKind: row.TriggerKind, RunID: row.ID, AgentID: row.AgentID, TriggeredBy: tr.person,
		ObjectID: tr.object, ThreadID: row.ThreadID, ChannelID: info.ChannelID, SpaceID: info.SpaceID, BillingMode: agent.BillingMode,
		ToolClass: agent.ToolClass, PermissionVersion: version,
	})
	if err != nil {
		return renewResult{}, errs.Wrap(errs.CodeInternalError, err, "runs: the grant of a renewal")
	}
	tok, err := issuer.Issue(ctx, g)
	if err != nil {
		return renewResult{}, err
	}
	// A retry with the replaced token keeps renewed_from_jti; a renewal of the current one records
	// it (09 4.5.1 step 5, AG-32).
	from := row.RenewedFromJTI
	if wasCurrent {
		from = c.jti
	}
	if _, err := s.d.Repo.RecordDelivery(ctx, DeliveryWrite{ID: row.ID, JTI: tok.JTI, RenewedFromJTI: from, BillingModeExpected: agent.BillingMode}); err != nil {
		return renewResult{}, err
	}
	return renewResult{grant: runs.TokenGrant{Token: tok.Token.Reveal(), ExpiresAt: tok.ExpiresAt}}, nil
}

// refuseRenewal applies a denial of step 4 (design note 4 d): the run fails with the reason the
// delivery check maps (AZ-M51), the denial is audited as at delivery, and 403
// agent_invocation_denied with that reason follows after the commit (ruling D-M2-09-8).
func (s *Service) refuseRenewal(ctx context.Context, row RunRow, channel ids.ID, eventType string, tr deliveryTrigger, authzReason string,
	agentActive bool, handle string) (renewResult, error) {
	reason := token.DeliveryReason(authzReason, agentActive)
	if _, err := s.endRun(ctx, row, lifecycle.StateFailed, reason, lifecycle.SetterServer, TransitionStore{}); err != nil {
		return renewResult{}, err
	}
	if err := s.auditDenial(ctx, tr.person, authzReason, row.ThreadID, auditing.Attrs{
		attrRunID: auditing.ID(row.ID), attrAgentID: auditing.ID(row.AgentID), attrStage: auditing.Code(stageRenewal),
		attrEventType: auditing.Code(eventType), attrTriggerKind: auditing.Code(triggerKindOf(eventType, row)),
	}); err != nil {
		return renewResult{}, err
	}
	return renewResult{committed: errs.New(errs.CodeAgentInvocationDenied, "").WithReason(reason), handle: handle, reason: reason,
		channel: channel, agent: row.AgentID}, nil
}

// renewalInteraction is the delivery an interaction token came with (M2-15, D-M2-15-22):
// agent.invocation for the interaction that opened the run (its payload names the interaction,
// also once the card was deleted), interaction.created with its interaction and run otherwise.
func renewalInteraction(in runs.DeliveryInput, row RunRow, c token.InvocationClaims) (runs.DeliveryInput, error) {
	ix, err := ids.Parse(c.InteractionID)
	if err != nil || ix.IsZero() {
		return runs.DeliveryInput{}, errs.New(errs.CodeInternalError, "runs: an interaction token without its interaction")
	}
	if row.TriggerKind == triggerKindInteraction && (row.TriggeringInteractionID == ix || row.TriggeringInteractionID.IsZero()) {
		p, err := json.Marshal(struct {
			InteractionID string `json:"interaction_id"`
		}{ix.String()})
		if err != nil {
			return runs.DeliveryInput{}, errs.Wrap(errs.CodeInternalError, err, "runs: the interaction of a renewal")
		}
		in.Type, in.Payload = token.EventAgentInvocation, p
		return in, nil
	}
	p, err := json.Marshal(map[string]map[string]string{"interaction": {"id": ix.String(), "run_id": row.ID.String()}})
	if err != nil {
		return runs.DeliveryInput{}, errs.Wrap(errs.CodeInternalError, err, "runs: the interaction of a renewal")
	}
	in.Type, in.ResourceKind, in.ResourceID, in.Payload = token.EventInteractionCreated, resourceInteraction, ix, p
	return in, nil
}

// renewalInput is the delivery the presented token came with, rebuilt from its claims for the
// resolver of the delivery check: trigger_kind message is agent.invocation, followup is
// agent.followup with its message, command (M2-16) is agent.invocation of the command run with the
// command of the token, interaction (M2-15) is agent.invocation for the interaction that opened the
// run and interaction.created for any other interaction of the run.
func renewalInput(row RunRow, c token.InvocationClaims) (runs.DeliveryInput, error) {
	in := runs.DeliveryInput{AgentID: row.AgentID, ResourceKind: resourceRun, ResourceID: row.ID}
	//exhaustive:ignore // autocomplete tokens are never renewed (default).
	switch trigger.Kind(c.TriggerKind) {
	case trigger.TriggerMessage:
		in.Type = token.EventAgentInvocation
	case trigger.TriggerTeam:
		// The token of a team run renews like the one of a message run (09 3.9.9).
		if row.TriggerKind != triggerKindTeam {
			return runs.DeliveryInput{}, errs.New(errs.CodeInvocationTokenInvalid, "").WithReason("invalid")
		}
		in.Type = token.EventAgentInvocation
	case trigger.TriggerFollowup:
		msg, err := ids.Parse(c.MessageID)
		if err != nil {
			return runs.DeliveryInput{}, errs.New(errs.CodeInternalError, "runs: a follow-up token without its message")
		}
		p, err := token.FollowupPayload(row.ID, row.ThreadID, msg)
		if err != nil {
			return runs.DeliveryInput{}, errs.Wrap(errs.CodeInternalError, err, "runs: the follow-up of a renewal")
		}
		in.Type, in.Payload = token.EventAgentFollowup, p
	case trigger.TriggerCommand:
		cmd, err := ids.Parse(c.CommandID)
		if err != nil || cmd.IsZero() {
			return runs.DeliveryInput{}, errs.New(errs.CodeInternalError, "runs: a command token without its command")
		}
		p, err := json.Marshal(struct {
			CommandID string `json:"command_id"`
		}{cmd.String()})
		if err != nil {
			return runs.DeliveryInput{}, errs.Wrap(errs.CodeInternalError, err, "runs: the command of a renewal")
		}
		in.Type, in.Payload = token.EventAgentInvocation, p
	case trigger.TriggerInteraction:
		return renewalInteraction(in, row, c)
	case trigger.TriggerWake:
		// The token of a wake run renews like the one of a message run (09 4.5.1); a wake input
		// starts nothing, so its token is never renewed (AR-04).
		if row.TriggerKind != triggerKindWake {
			return runs.DeliveryInput{}, errs.New(errs.CodeInvocationTokenInvalid, "").WithReason("invalid")
		}
		in.Type = token.EventAgentInvocation
	default:
		return runs.DeliveryInput{}, errs.New(errs.CodeInternalError, "runs: no renewal for the trigger kind of this token yet")
	}
	return in, nil
}
