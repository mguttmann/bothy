// SPDX-License-Identifier: Apache-2.0

// Package token holds the rules of what the server hands to an agent (09 4.5, 05 section 5,
// 04 section 15):
//
//   - NewInvocationClaims builds the claims of an InvocationGrant after the table of trigger kinds
//     and refuses an incomplete grant; ParseInvocationToken checks the header (alg EdDSA, typ
//     agent-invocation+jwt byte for byte, a kid) with kernel/jose, and CheckInvocationClaims
//     compares iss, aud, run, iat and exp with the expectation of the server.
//   - StartVerdict and RenewVerdict decide whether a token is current for startRun, resumeRun and
//     the renewal; ActingForVerdict binds a request to the run of its token.
//   - DeliveryMatrix and DeliveryGrant decide which events carry a token and with which grant, and
//     the payload builders write agent.invocation, agent.followup and agent.wake_input.
//   - FeedSources names the source of every element of a run context.
//
// It builds on the packages trigger, lifecycle, wake and field; it has no I/O, no clock and no
// context, and the signing itself happens in the application layer.
package token
