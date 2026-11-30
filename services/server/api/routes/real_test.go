// SPDX-License-Identifier: Apache-2.0

package routes_test

import (
	"context"
	"os"
	"strings"
	"testing"

	"go.yaml.in/yaml/v3"

	"github.com/OWNER/bothy/services/server/api/rest"
	"github.com/OWNER/bothy/services/server/api/routes"
)

// stubServer implements the enabled operations without behaviour; Build only registers them.
type stubServer struct{}

func (stubServer) ListGroups(context.Context, rest.ListGroupsRequestObject) (rest.ListGroupsResponseObject, error) {
	return nil, nil
}

func (stubServer) GetThreadCosts(context.Context, rest.GetThreadCostsRequestObject) (rest.GetThreadCostsResponseObject, error) {
	return nil, nil
}

func (stubServer) ListPrices(context.Context, rest.ListPricesRequestObject) (rest.ListPricesResponseObject, error) {
	return nil, nil
}

func (stubServer) GetStatus(context.Context, rest.GetStatusRequestObject) (rest.GetStatusResponseObject, error) {
	return nil, nil
}

func (stubServer) ListGdprRequests(context.Context, rest.ListGdprRequestsRequestObject) (rest.ListGdprRequestsResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateGdprRequest(context.Context, rest.CreateGdprRequestRequestObject) (rest.CreateGdprRequestResponseObject, error) {
	return nil, nil
}

func (stubServer) GetGdprRequest(context.Context, rest.GetGdprRequestRequestObject) (rest.GetGdprRequestResponseObject, error) {
	return nil, nil
}

func (stubServer) DecideGdprRequest(context.Context, rest.DecideGdprRequestRequestObject) (rest.DecideGdprRequestResponseObject, error) {
	return nil, nil
}

func (stubServer) DownloadGdprExport(context.Context, rest.DownloadGdprExportRequestObject) (rest.DownloadGdprExportResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateStatusComponent(context.Context, rest.CreateStatusComponentRequestObject) (rest.CreateStatusComponentResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteStatusComponent(context.Context, rest.DeleteStatusComponentRequestObject) (rest.DeleteStatusComponentResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateStatusComponent(context.Context, rest.UpdateStatusComponentRequestObject) (rest.UpdateStatusComponentResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateStatusIncident(context.Context, rest.CreateStatusIncidentRequestObject) (rest.CreateStatusIncidentResponseObject, error) {
	return nil, nil
}

func (stubServer) AddStatusIncidentUpdate(context.Context, rest.AddStatusIncidentUpdateRequestObject) (rest.AddStatusIncidentUpdateResponseObject, error) {
	return nil, nil
}

func (stubServer) GetPublicStatus(context.Context, rest.GetPublicStatusRequestObject) (rest.GetPublicStatusResponseObject, error) {
	return nil, nil
}

func (stubServer) CreatePrice(context.Context, rest.CreatePriceRequestObject) (rest.CreatePriceResponseObject, error) {
	return nil, nil
}

func (stubServer) ClosePrice(context.Context, rest.ClosePriceRequestObject) (rest.ClosePriceResponseObject, error) {
	return nil, nil
}

func (stubServer) ReconcileCosts(context.Context, rest.ReconcileCostsRequestObject) (rest.ReconcileCostsResponseObject, error) {
	return nil, nil
}

func (stubServer) SubmitCostReconciliation(context.Context, rest.SubmitCostReconciliationRequestObject) (rest.SubmitCostReconciliationResponseObject, error) {
	return nil, nil
}

func (stubServer) ListCostEstimates(context.Context, rest.ListCostEstimatesRequestObject) (rest.ListCostEstimatesResponseObject, error) {
	return nil, nil
}

func (stubServer) GetUsageStats(context.Context, rest.GetUsageStatsRequestObject) (rest.GetUsageStatsResponseObject, error) {
	return nil, nil
}

func (stubServer) GetRunStats(context.Context, rest.GetRunStatsRequestObject) (rest.GetRunStatsResponseObject, error) {
	return nil, nil
}

func (stubServer) GetToolCallStats(context.Context, rest.GetToolCallStatsRequestObject) (rest.GetToolCallStatsResponseObject, error) {
	return nil, nil
}

func (stubServer) GetErrorStats(context.Context, rest.GetErrorStatsRequestObject) (rest.GetErrorStatsResponseObject, error) {
	return nil, nil
}

func (stubServer) GetCostStats(context.Context, rest.GetCostStatsRequestObject) (rest.GetCostStatsResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateGroup(context.Context, rest.CreateGroupRequestObject) (rest.CreateGroupResponseObject, error) {
	return nil, nil
}

func (stubServer) GetGroup(context.Context, rest.GetGroupRequestObject) (rest.GetGroupResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateGroup(context.Context, rest.UpdateGroupRequestObject) (rest.UpdateGroupResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteGroup(context.Context, rest.DeleteGroupRequestObject) (rest.DeleteGroupResponseObject, error) {
	return nil, nil
}

func (stubServer) ListGroupMembers(context.Context, rest.ListGroupMembersRequestObject) (rest.ListGroupMembersResponseObject, error) {
	return nil, nil
}

func (stubServer) AddGroupMember(context.Context, rest.AddGroupMemberRequestObject) (rest.AddGroupMemberResponseObject, error) {
	return nil, nil
}

func (stubServer) RemoveGroupMember(context.Context, rest.RemoveGroupMemberRequestObject) (rest.RemoveGroupMemberResponseObject, error) {
	return nil, nil
}

func (stubServer) ExtendGroupMember(context.Context, rest.ExtendGroupMemberRequestObject) (rest.ExtendGroupMemberResponseObject, error) {
	return nil, nil
}

func (stubServer) ListGrants(context.Context, rest.ListGrantsRequestObject) (rest.ListGrantsResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateGrant(context.Context, rest.CreateGrantRequestObject) (rest.CreateGrantResponseObject, error) {
	return nil, nil
}

func (stubServer) GetGrant(context.Context, rest.GetGrantRequestObject) (rest.GetGrantResponseObject, error) {
	return nil, nil
}

func (stubServer) RevokeGrant(context.Context, rest.RevokeGrantRequestObject) (rest.RevokeGrantResponseObject, error) {
	return nil, nil
}

func (stubServer) ExplainSpaceAccess(context.Context, rest.ExplainSpaceAccessRequestObject) (rest.ExplainSpaceAccessResponseObject, error) {
	return nil, nil
}

func (stubServer) ExplainChannelAccess(context.Context, rest.ExplainChannelAccessRequestObject) (rest.ExplainChannelAccessResponseObject, error) {
	return nil, nil
}

func (stubServer) PreviewGrant(context.Context, rest.PreviewGrantRequestObject) (rest.PreviewGrantResponseObject, error) {
	return nil, nil
}

func (stubServer) ViewAsUser(context.Context, rest.ViewAsUserRequestObject) (rest.ViewAsUserResponseObject, error) {
	return nil, nil
}

func (stubServer) ListPermissionHints(context.Context, rest.ListPermissionHintsRequestObject) (rest.ListPermissionHintsResponseObject, error) {
	return nil, nil
}

func (stubServer) ListExpiringAccess(context.Context, rest.ListExpiringAccessRequestObject) (rest.ListExpiringAccessResponseObject, error) {
	return nil, nil
}

func (stubServer) ListApps(context.Context, rest.ListAppsRequestObject) (rest.ListAppsResponseObject, error) {
	return nil, nil
}

func (stubServer) InstallApp(context.Context, rest.InstallAppRequestObject) (rest.InstallAppResponseObject, error) {
	return nil, nil
}

func (stubServer) ValidateManifest(context.Context, rest.ValidateManifestRequestObject) (rest.ValidateManifestResponseObject, error) {
	return nil, nil
}

func (stubServer) GetApp(context.Context, rest.GetAppRequestObject) (rest.GetAppResponseObject, error) {
	return nil, nil
}

func (stubServer) UpgradeAppManifest(context.Context, rest.UpgradeAppManifestRequestObject) (rest.UpgradeAppManifestResponseObject, error) {
	return nil, nil
}

func (stubServer) SetAppScopes(context.Context, rest.SetAppScopesRequestObject) (rest.SetAppScopesResponseObject, error) {
	return nil, nil
}

func (stubServer) SuspendApp(context.Context, rest.SuspendAppRequestObject) (rest.SuspendAppResponseObject, error) {
	return nil, nil
}

func (stubServer) ResumeApp(context.Context, rest.ResumeAppRequestObject) (rest.ResumeAppResponseObject, error) {
	return nil, nil
}

func (stubServer) UninstallApp(context.Context, rest.UninstallAppRequestObject) (rest.UninstallAppResponseObject, error) {
	return nil, nil
}

func (stubServer) ListAuditEvents(context.Context, rest.ListAuditEventsRequestObject) (rest.ListAuditEventsResponseObject, error) {
	return nil, nil
}

func (stubServer) ExportAuditEvents(context.Context, rest.ExportAuditEventsRequestObject) (rest.ExportAuditEventsResponseObject, error) {
	return nil, nil
}

func (stubServer) ExportChannel(context.Context, rest.ExportChannelRequestObject) (rest.ExportChannelResponseObject, error) {
	return nil, nil
}

func (stubServer) VerifyAuditChain(context.Context, rest.VerifyAuditChainRequestObject) (rest.VerifyAuditChainResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateStepUpChallenge(context.Context, rest.CreateStepUpChallengeRequestObject) (rest.CreateStepUpChallengeResponseObject, error) {
	return nil, nil
}

func (stubServer) CompleteStepUpWithDeviceKey(context.Context, rest.CompleteStepUpWithDeviceKeyRequestObject) (rest.CompleteStepUpWithDeviceKeyResponseObject, error) {
	return nil, nil
}

func (stubServer) RefreshToken(context.Context, rest.RefreshTokenRequestObject) (rest.RefreshTokenResponseObject, error) {
	return nil, nil
}

func (stubServer) Logout(context.Context, rest.LogoutRequestObject) (rest.LogoutResponseObject, error) {
	return nil, nil
}

func (stubServer) ListMySessions(context.Context, rest.ListMySessionsRequestObject) (rest.ListMySessionsResponseObject, error) {
	return nil, nil
}

func (stubServer) ListUserSessions(context.Context, rest.ListUserSessionsRequestObject) (rest.ListUserSessionsResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateExtensionSession(context.Context, rest.CreateExtensionSessionRequestObject) (rest.CreateExtensionSessionResponseObject, error) {
	return nil, nil
}

func (stubServer) GetDevice(context.Context, rest.GetDeviceRequestObject) (rest.GetDeviceResponseObject, error) {
	return nil, nil
}

func (stubServer) ListMyDevices(context.Context, rest.ListMyDevicesRequestObject) (rest.ListMyDevicesResponseObject, error) {
	return nil, nil
}

func (stubServer) ListUserDevices(context.Context, rest.ListUserDevicesRequestObject) (rest.ListUserDevicesResponseObject, error) {
	return nil, nil
}

func (stubServer) AddOwner(context.Context, rest.AddOwnerRequestObject) (rest.AddOwnerResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateUser(context.Context, rest.CreateUserRequestObject) (rest.CreateUserResponseObject, error) {
	return nil, nil
}

func (stubServer) EnableUser(context.Context, rest.EnableUserRequestObject) (rest.EnableUserResponseObject, error) {
	return nil, nil
}

func (stubServer) GetMe(context.Context, rest.GetMeRequestObject) (rest.GetMeResponseObject, error) {
	return nil, nil
}

func (stubServer) GetUser(context.Context, rest.GetUserRequestObject) (rest.GetUserResponseObject, error) {
	return nil, nil
}

func (stubServer) ListOwners(context.Context, rest.ListOwnersRequestObject) (rest.ListOwnersResponseObject, error) {
	return nil, nil
}

func (stubServer) ListUsers(context.Context, rest.ListUsersRequestObject) (rest.ListUsersResponseObject, error) {
	return nil, nil
}

func (stubServer) RevokeOwner(context.Context, rest.RevokeOwnerRequestObject) (rest.RevokeOwnerResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateMyProfile(context.Context, rest.UpdateMyProfileRequestObject) (rest.UpdateMyProfileResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateUser(context.Context, rest.UpdateUserRequestObject) (rest.UpdateUserResponseObject, error) {
	return nil, nil
}

func (stubServer) ListAgentWebhookSubscriptions(context.Context, rest.ListAgentWebhookSubscriptionsRequestObject) (rest.ListAgentWebhookSubscriptionsResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateAgentWebhookSubscription(context.Context, rest.CreateAgentWebhookSubscriptionRequestObject) (rest.CreateAgentWebhookSubscriptionResponseObject, error) {
	return nil, nil
}

func (stubServer) ListWebhookSubscriptions(context.Context, rest.ListWebhookSubscriptionsRequestObject) (rest.ListWebhookSubscriptionsResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateWebhookSubscription(context.Context, rest.CreateWebhookSubscriptionRequestObject) (rest.CreateWebhookSubscriptionResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateWebhookSubscription(context.Context, rest.UpdateWebhookSubscriptionRequestObject) (rest.UpdateWebhookSubscriptionResponseObject, error) {
	return nil, nil
}

func (stubServer) ListIncomingWebhooks(context.Context, rest.ListIncomingWebhooksRequestObject) (rest.ListIncomingWebhooksResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateIncomingWebhook(context.Context, rest.CreateIncomingWebhookRequestObject) (rest.CreateIncomingWebhookResponseObject, error) {
	return nil, nil
}

func (stubServer) RevokeIncomingWebhook(context.Context, rest.RevokeIncomingWebhookRequestObject) (rest.RevokeIncomingWebhookResponseObject, error) {
	return nil, nil
}

func (stubServer) PostIncomingWebhook(context.Context, rest.PostIncomingWebhookRequestObject) (rest.PostIncomingWebhookResponseObject, error) {
	return nil, nil
}

func (stubServer) PostIncomingWebhookWithBearer(context.Context, rest.PostIncomingWebhookWithBearerRequestObject) (rest.PostIncomingWebhookWithBearerResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteWebhookSubscription(context.Context, rest.DeleteWebhookSubscriptionRequestObject) (rest.DeleteWebhookSubscriptionResponseObject, error) {
	return nil, nil
}

func (stubServer) ListWebhookDeliveries(context.Context, rest.ListWebhookDeliveriesRequestObject) (rest.ListWebhookDeliveriesResponseObject, error) {
	return nil, nil
}

func (stubServer) RedeliverWebhook(context.Context, rest.RedeliverWebhookRequestObject) (rest.RedeliverWebhookResponseObject, error) {
	return nil, nil
}

func (stubServer) GetWebhookKeys(context.Context, rest.GetWebhookKeysRequestObject) (rest.GetWebhookKeysResponseObject, error) {
	return nil, nil
}

func (stubServer) GetJwks(context.Context, rest.GetJwksRequestObject) (rest.GetJwksResponseObject, error) {
	return nil, nil
}

func (stubServer) ListTokens(context.Context, rest.ListTokensRequestObject) (rest.ListTokensResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateToken(context.Context, rest.CreateTokenRequestObject) (rest.CreateTokenResponseObject, error) {
	return nil, nil
}

func (stubServer) RevokeToken(context.Context, rest.RevokeTokenRequestObject) (rest.RevokeTokenResponseObject, error) {
	return nil, nil
}

func (stubServer) DisableUser(context.Context, rest.DisableUserRequestObject) (rest.DisableUserResponseObject, error) {
	return nil, nil
}

func (stubServer) RevokeDevice(context.Context, rest.RevokeDeviceRequestObject) (rest.RevokeDeviceResponseObject, error) {
	return nil, nil
}

func (stubServer) RevokeSession(context.Context, rest.RevokeSessionRequestObject) (rest.RevokeSessionResponseObject, error) {
	return nil, nil
}

func (stubServer) RotateSigningKey(context.Context, rest.RotateSigningKeyRequestObject) (rest.RotateSigningKeyResponseObject, error) {
	return nil, nil
}

func (stubServer) GetDiscovery(context.Context, rest.GetDiscoveryRequestObject) (rest.GetDiscoveryResponseObject, error) {
	return nil, nil
}

func (stubServer) GetInstance(context.Context, rest.GetInstanceRequestObject) (rest.GetInstanceResponseObject, error) {
	return nil, nil
}

func (stubServer) ListFeatureFlags(context.Context, rest.ListFeatureFlagsRequestObject) (rest.ListFeatureFlagsResponseObject, error) {
	return nil, nil
}

func (stubServer) PutFeatureFlag(context.Context, rest.PutFeatureFlagRequestObject) (rest.PutFeatureFlagResponseObject, error) {
	return nil, nil
}

func (stubServer) ListInstanceSettings(context.Context, rest.ListInstanceSettingsRequestObject) (rest.ListInstanceSettingsResponseObject, error) {
	return nil, nil
}

func (stubServer) PutInstanceSetting(context.Context, rest.PutInstanceSettingRequestObject) (rest.PutInstanceSettingResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateBranding(context.Context, rest.UpdateBrandingRequestObject) (rest.UpdateBrandingResponseObject, error) {
	return nil, nil
}

func (stubServer) GetProblemType(context.Context, rest.GetProblemTypeRequestObject) (rest.GetProblemTypeResponseObject, error) {
	return nil, nil
}

func (stubServer) ListIdentityProviders(context.Context, rest.ListIdentityProvidersRequestObject) (rest.ListIdentityProvidersResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateIdentityProvider(context.Context, rest.CreateIdentityProviderRequestObject) (rest.CreateIdentityProviderResponseObject, error) {
	return nil, nil
}

func (stubServer) GetIdentityProvider(context.Context, rest.GetIdentityProviderRequestObject) (rest.GetIdentityProviderResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateIdentityProvider(context.Context, rest.UpdateIdentityProviderRequestObject) (rest.UpdateIdentityProviderResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteIdentityProvider(context.Context, rest.DeleteIdentityProviderRequestObject) (rest.DeleteIdentityProviderResponseObject, error) {
	return nil, nil
}

func (stubServer) GetMyCredentials(context.Context, rest.GetMyCredentialsRequestObject) (rest.GetMyCredentialsResponseObject, error) {
	return nil, nil
}

func (stubServer) GetUserCredentials(context.Context, rest.GetUserCredentialsRequestObject) (rest.GetUserCredentialsResponseObject, error) {
	return nil, nil
}

func (stubServer) UnlinkIdentity(context.Context, rest.UnlinkIdentityRequestObject) (rest.UnlinkIdentityResponseObject, error) {
	return nil, nil
}

func (stubServer) BeginPasskeyLogin(context.Context, rest.BeginPasskeyLoginRequestObject) (rest.BeginPasskeyLoginResponseObject, error) {
	return nil, nil
}

func (stubServer) CompletePasskeyLogin(context.Context, rest.CompletePasskeyLoginRequestObject) (rest.CompletePasskeyLoginResponseObject, error) {
	return nil, nil
}

func (stubServer) BeginEnrollment(context.Context, rest.BeginEnrollmentRequestObject) (rest.BeginEnrollmentResponseObject, error) {
	return nil, nil
}

func (stubServer) CompleteEnrollment(context.Context, rest.CompleteEnrollmentRequestObject) (rest.CompleteEnrollmentResponseObject, error) {
	return nil, nil
}

func (stubServer) BeginPasskeyRegistration(context.Context, rest.BeginPasskeyRegistrationRequestObject) (rest.BeginPasskeyRegistrationResponseObject, error) {
	return nil, nil
}

func (stubServer) CompletePasskeyRegistration(context.Context, rest.CompletePasskeyRegistrationRequestObject) (rest.CompletePasskeyRegistrationResponseObject, error) {
	return nil, nil
}

func (stubServer) RevokePasskey(context.Context, rest.RevokePasskeyRequestObject) (rest.RevokePasskeyResponseObject, error) {
	return nil, nil
}

func (stubServer) CompleteStepUpWithPasskey(context.Context, rest.CompleteStepUpWithPasskeyRequestObject) (rest.CompleteStepUpWithPasskeyResponseObject, error) {
	return nil, nil
}

func (stubServer) RedeemEnrollmentCode(context.Context, rest.RedeemEnrollmentCodeRequestObject) (rest.RedeemEnrollmentCodeResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateEnrollmentCode(context.Context, rest.CreateEnrollmentCodeRequestObject) (rest.CreateEnrollmentCodeResponseObject, error) {
	return nil, nil
}

func (stubServer) ApproveDevice(context.Context, rest.ApproveDeviceRequestObject) (rest.ApproveDeviceResponseObject, error) {
	return nil, nil
}

func (stubServer) BeginPairing(context.Context, rest.BeginPairingRequestObject) (rest.BeginPairingResponseObject, error) {
	return nil, nil
}

func (stubServer) ApprovePairing(context.Context, rest.ApprovePairingRequestObject) (rest.ApprovePairingResponseObject, error) {
	return nil, nil
}

func (stubServer) CompletePairing(context.Context, rest.CompletePairingRequestObject) (rest.CompletePairingResponseObject, error) {
	return nil, nil
}

func (stubServer) BeginOidcLogin(context.Context, rest.BeginOidcLoginRequestObject) (rest.BeginOidcLoginResponseObject, error) {
	return nil, nil
}

func (stubServer) HandleOidcCallback(context.Context, rest.HandleOidcCallbackRequestObject) (rest.HandleOidcCallbackResponseObject, error) {
	return nil, nil
}

func (stubServer) CompleteOidcLogin(context.Context, rest.CompleteOidcLoginRequestObject) (rest.CompleteOidcLoginResponseObject, error) {
	return nil, nil
}

func (stubServer) BeginIdentityLink(context.Context, rest.BeginIdentityLinkRequestObject) (rest.BeginIdentityLinkResponseObject, error) {
	return nil, nil
}

func (stubServer) CompleteIdentityLink(context.Context, rest.CompleteIdentityLinkRequestObject) (rest.CompleteIdentityLinkResponseObject, error) {
	return nil, nil
}

func (stubServer) LoginWithTrustedHeader(context.Context, rest.LoginWithTrustedHeaderRequestObject) (rest.LoginWithTrustedHeaderResponseObject, error) {
	return nil, nil
}

func (stubServer) ListSpaces(context.Context, rest.ListSpacesRequestObject) (rest.ListSpacesResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateSpace(context.Context, rest.CreateSpaceRequestObject) (rest.CreateSpaceResponseObject, error) {
	return nil, nil
}

func (stubServer) GetSpace(context.Context, rest.GetSpaceRequestObject) (rest.GetSpaceResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateSpace(context.Context, rest.UpdateSpaceRequestObject) (rest.UpdateSpaceResponseObject, error) {
	return nil, nil
}

func (stubServer) MoveSpace(context.Context, rest.MoveSpaceRequestObject) (rest.MoveSpaceResponseObject, error) {
	return nil, nil
}

func (stubServer) ArchiveSpace(context.Context, rest.ArchiveSpaceRequestObject) (rest.ArchiveSpaceResponseObject, error) {
	return nil, nil
}

func (stubServer) PutMySidebarSpace(context.Context, rest.PutMySidebarSpaceRequestObject) (rest.PutMySidebarSpaceResponseObject, error) {
	return nil, nil
}

func (stubServer) PutMySidebarChannel(context.Context, rest.PutMySidebarChannelRequestObject) (rest.PutMySidebarChannelResponseObject, error) {
	return nil, nil
}

func (stubServer) ListSpaceChannels(context.Context, rest.ListSpaceChannelsRequestObject) (rest.ListSpaceChannelsResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateChannel(context.Context, rest.CreateChannelRequestObject) (rest.CreateChannelResponseObject, error) {
	return nil, nil
}

func (stubServer) GetChannel(context.Context, rest.GetChannelRequestObject) (rest.GetChannelResponseObject, error) {
	return nil, nil
}

func (stubServer) GetChannelBehavior(context.Context, rest.GetChannelBehaviorRequestObject) (rest.GetChannelBehaviorResponseObject, error) {
	return nil, nil
}

func (stubServer) PutChannelBehavior(context.Context, rest.PutChannelBehaviorRequestObject) (rest.PutChannelBehaviorResponseObject, error) {
	return nil, nil
}

func (stubServer) ListServedChannels(context.Context, rest.ListServedChannelsRequestObject) (rest.ListServedChannelsResponseObject, error) {
	return nil, nil
}

func (stubServer) GetServedChannelConfig(context.Context, rest.GetServedChannelConfigRequestObject) (rest.GetServedChannelConfigResponseObject, error) {
	return nil, nil
}

func (stubServer) PutProjectBinding(context.Context, rest.PutProjectBindingRequestObject) (rest.PutProjectBindingResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteProjectBinding(context.Context, rest.DeleteProjectBindingRequestObject) (rest.DeleteProjectBindingResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateChannel(context.Context, rest.UpdateChannelRequestObject) (rest.UpdateChannelResponseObject, error) {
	return nil, nil
}

func (stubServer) MoveChannel(context.Context, rest.MoveChannelRequestObject) (rest.MoveChannelResponseObject, error) {
	return nil, nil
}

func (stubServer) ArchiveChannel(context.Context, rest.ArchiveChannelRequestObject) (rest.ArchiveChannelResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteSpace(context.Context, rest.DeleteSpaceRequestObject) (rest.DeleteSpaceResponseObject, error) {
	return nil, nil
}

func (stubServer) RestoreSpace(context.Context, rest.RestoreSpaceRequestObject) (rest.RestoreSpaceResponseObject, error) {
	return nil, nil
}

func (stubServer) GetSpaceDeletion(context.Context, rest.GetSpaceDeletionRequestObject) (rest.GetSpaceDeletionResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteChannel(context.Context, rest.DeleteChannelRequestObject) (rest.DeleteChannelResponseObject, error) {
	return nil, nil
}

func (stubServer) RestoreChannel(context.Context, rest.RestoreChannelRequestObject) (rest.RestoreChannelResponseObject, error) {
	return nil, nil
}

func (stubServer) GetChannelDeletion(context.Context, rest.GetChannelDeletionRequestObject) (rest.GetChannelDeletionResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteThread(context.Context, rest.DeleteThreadRequestObject) (rest.DeleteThreadResponseObject, error) {
	return nil, nil
}

func (stubServer) RestoreThread(context.Context, rest.RestoreThreadRequestObject) (rest.RestoreThreadResponseObject, error) {
	return nil, nil
}

func (stubServer) GetThreadDeletion(context.Context, rest.GetThreadDeletionRequestObject) (rest.GetThreadDeletionResponseObject, error) {
	return nil, nil
}

func (stubServer) SetSpaceOperator(context.Context, rest.SetSpaceOperatorRequestObject) (rest.SetSpaceOperatorResponseObject, error) {
	return nil, nil
}

func (stubServer) SetChannelOperator(context.Context, rest.SetChannelOperatorRequestObject) (rest.SetChannelOperatorResponseObject, error) {
	return nil, nil
}

func (stubServer) ListForumTags(context.Context, rest.ListForumTagsRequestObject) (rest.ListForumTagsResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateForumTag(context.Context, rest.CreateForumTagRequestObject) (rest.CreateForumTagResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateForumTag(context.Context, rest.UpdateForumTagRequestObject) (rest.UpdateForumTagResponseObject, error) {
	return nil, nil
}

func (stubServer) MoveForumTag(context.Context, rest.MoveForumTagRequestObject) (rest.MoveForumTagResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteForumTag(context.Context, rest.DeleteForumTagRequestObject) (rest.DeleteForumTagResponseObject, error) {
	return nil, nil
}

func (stubServer) ListChannelThreads(context.Context, rest.ListChannelThreadsRequestObject) (rest.ListChannelThreadsResponseObject, error) {
	return nil, nil
}

func (stubServer) GetThread(context.Context, rest.GetThreadRequestObject) (rest.GetThreadResponseObject, error) {
	return nil, nil
}

func (stubServer) SetThreadTitle(context.Context, rest.SetThreadTitleRequestObject) (rest.SetThreadTitleResponseObject, error) {
	return nil, nil
}

func (stubServer) CloseThread(context.Context, rest.CloseThreadRequestObject) (rest.CloseThreadResponseObject, error) {
	return nil, nil
}

func (stubServer) ReopenThread(context.Context, rest.ReopenThreadRequestObject) (rest.ReopenThreadResponseObject, error) {
	return nil, nil
}

func (stubServer) MoveThread(context.Context, rest.MoveThreadRequestObject) (rest.MoveThreadResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateMessage(context.Context, rest.CreateMessageRequestObject) (rest.CreateMessageResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateThread(context.Context, rest.CreateThreadRequestObject) (rest.CreateThreadResponseObject, error) {
	return nil, nil
}

func (stubServer) ListMyMentions(context.Context, rest.ListMyMentionsRequestObject) (rest.ListMyMentionsResponseObject, error) {
	return nil, nil
}

func (stubServer) ListMyTemplates(context.Context, rest.ListMyTemplatesRequestObject) (rest.ListMyTemplatesResponseObject, error) {
	return nil, nil
}

func (stubServer) ListTemplates(context.Context, rest.ListTemplatesRequestObject) (rest.ListTemplatesResponseObject, error) {
	return nil, nil
}

func (stubServer) CreatePersonalTemplate(context.Context, rest.CreatePersonalTemplateRequestObject) (rest.CreatePersonalTemplateResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateChannelTemplate(context.Context, rest.CreateChannelTemplateRequestObject) (rest.CreateChannelTemplateResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateTemplate(context.Context, rest.UpdateTemplateRequestObject) (rest.UpdateTemplateResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteTemplate(context.Context, rest.DeleteTemplateRequestObject) (rest.DeleteTemplateResponseObject, error) {
	return nil, nil
}

func (stubServer) ListThreadMessages(context.Context, rest.ListThreadMessagesRequestObject) (rest.ListThreadMessagesResponseObject, error) {
	return nil, nil
}

func (stubServer) GetMessage(context.Context, rest.GetMessageRequestObject) (rest.GetMessageResponseObject, error) {
	return nil, nil
}

func (stubServer) GetRun(context.Context, rest.GetRunRequestObject) (rest.GetRunResponseObject, error) {
	return nil, nil
}

func (stubServer) GetRunContext(context.Context, rest.GetRunContextRequestObject) (rest.GetRunContextResponseObject, error) {
	return nil, nil
}

func (stubServer) ListThreadRuns(context.Context, rest.ListThreadRunsRequestObject) (rest.ListThreadRunsResponseObject, error) {
	return nil, nil
}

func (stubServer) ListRunSteps(context.Context, rest.ListRunStepsRequestObject) (rest.ListRunStepsResponseObject, error) {
	return nil, nil
}

func (stubServer) StartRun(context.Context, rest.StartRunRequestObject) (rest.StartRunResponseObject, error) {
	return nil, nil
}

func (stubServer) PatchRun(context.Context, rest.PatchRunRequestObject) (rest.PatchRunResponseObject, error) {
	return nil, nil
}

func (stubServer) ResumeRun(context.Context, rest.ResumeRunRequestObject) (rest.ResumeRunResponseObject, error) {
	return nil, nil
}

func (stubServer) RenewInvocationToken(context.Context, rest.RenewInvocationTokenRequestObject) (rest.RenewInvocationTokenResponseObject, error) {
	return nil, nil
}

func (stubServer) AwaitRunInput(context.Context, rest.AwaitRunInputRequestObject) (rest.AwaitRunInputResponseObject, error) {
	return nil, nil
}

func (stubServer) FinishRun(context.Context, rest.FinishRunRequestObject) (rest.FinishRunResponseObject, error) {
	return nil, nil
}

func (stubServer) ListImports(context.Context, rest.ListImportsRequestObject) (rest.ListImportsResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateImport(context.Context, rest.CreateImportRequestObject) (rest.CreateImportResponseObject, error) {
	return nil, nil
}

func (stubServer) GetImport(context.Context, rest.GetImportRequestObject) (rest.GetImportResponseObject, error) {
	return nil, nil
}

func (stubServer) ListImportItems(context.Context, rest.ListImportItemsRequestObject) (rest.ListImportItemsResponseObject, error) {
	return nil, nil
}

func (stubServer) StartImport(context.Context, rest.StartImportRequestObject) (rest.StartImportResponseObject, error) {
	return nil, nil
}

func (stubServer) PauseImport(context.Context, rest.PauseImportRequestObject) (rest.PauseImportResponseObject, error) {
	return nil, nil
}

func (stubServer) CancelImport(context.Context, rest.CancelImportRequestObject) (rest.CancelImportResponseObject, error) {
	return nil, nil
}

func (stubServer) CompleteImport(context.Context, rest.CompleteImportRequestObject) (rest.CompleteImportResponseObject, error) {
	return nil, nil
}

func (stubServer) SetImportLead(context.Context, rest.SetImportLeadRequestObject) (rest.SetImportLeadResponseObject, error) {
	return nil, nil
}

func (stubServer) ApplyImportBatch(context.Context, rest.ApplyImportBatchRequestObject) (rest.ApplyImportBatchResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateImportFile(context.Context, rest.CreateImportFileRequestObject) (rest.CreateImportFileResponseObject, error) {
	return nil, nil
}

func (stubServer) UploadImportFilePart(context.Context, rest.UploadImportFilePartRequestObject) (rest.UploadImportFilePartResponseObject, error) {
	return nil, nil
}

func (stubServer) CompleteImportFile(context.Context, rest.CompleteImportFileRequestObject) (rest.CompleteImportFileResponseObject, error) {
	return nil, nil
}

func (stubServer) SetImportCursor(context.Context, rest.SetImportCursorRequestObject) (rest.SetImportCursorResponseObject, error) {
	return nil, nil
}

func (stubServer) SetChannelReadOnly(context.Context, rest.SetChannelReadOnlyRequestObject) (rest.SetChannelReadOnlyResponseObject, error) {
	return nil, nil
}

func (stubServer) CancelRun(context.Context, rest.CancelRunRequestObject) (rest.CancelRunResponseObject, error) {
	return nil, nil
}

func (stubServer) RetryRun(context.Context, rest.RetryRunRequestObject) (rest.RetryRunResponseObject, error) {
	return nil, nil
}

func (stubServer) RetriggerMessage(context.Context, rest.RetriggerMessageRequestObject) (rest.RetriggerMessageResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateInteraction(context.Context, rest.CreateInteractionRequestObject) (rest.CreateInteractionResponseObject, error) {
	return nil, nil
}

func (stubServer) RespondToInteraction(context.Context, rest.RespondToInteractionRequestObject) (rest.RespondToInteractionResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateComponent(context.Context, rest.UpdateComponentRequestObject) (rest.UpdateComponentResponseObject, error) {
	return nil, nil
}

func (stubServer) ListActiveRuns(context.Context, rest.ListActiveRunsRequestObject) (rest.ListActiveRunsResponseObject, error) {
	return nil, nil
}

func (stubServer) ListRunHistory(context.Context, rest.ListRunHistoryRequestObject) (rest.ListRunHistoryResponseObject, error) {
	return nil, nil
}

func (stubServer) ListAgentProjectFolders(context.Context, rest.ListAgentProjectFoldersRequestObject) (rest.ListAgentProjectFoldersResponseObject, error) {
	return nil, nil
}

func (stubServer) GetAgentDefinition(context.Context, rest.GetAgentDefinitionRequestObject) (rest.GetAgentDefinitionResponseObject, error) {
	return nil, nil
}

func (stubServer) ListAgentDefinitionVersions(context.Context, rest.ListAgentDefinitionVersionsRequestObject) (rest.ListAgentDefinitionVersionsResponseObject, error) {
	return nil, nil
}

func (stubServer) PutAgentDefinition(context.Context, rest.PutAgentDefinitionRequestObject) (rest.PutAgentDefinitionResponseObject, error) {
	return nil, nil
}

func (stubServer) SetAgentHost(context.Context, rest.SetAgentHostRequestObject) (rest.SetAgentHostResponseObject, error) {
	return nil, nil
}

func (stubServer) ListHostedAgents(context.Context, rest.ListHostedAgentsRequestObject) (rest.ListHostedAgentsResponseObject, error) {
	return nil, nil
}

func (stubServer) IssueHostedAgentToken(context.Context, rest.IssueHostedAgentTokenRequestObject) (rest.IssueHostedAgentTokenResponseObject, error) {
	return nil, nil
}

func (stubServer) CancelRunWake(context.Context, rest.CancelRunWakeRequestObject) (rest.CancelRunWakeResponseObject, error) {
	return nil, nil
}

func (stubServer) CheckRunLaunch(context.Context, rest.CheckRunLaunchRequestObject) (rest.CheckRunLaunchResponseObject, error) {
	return nil, nil
}

func (stubServer) CheckRunWake(context.Context, rest.CheckRunWakeRequestObject) (rest.CheckRunWakeResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateRunWake(context.Context, rest.CreateRunWakeRequestObject) (rest.CreateRunWakeResponseObject, error) {
	return nil, nil
}

func (stubServer) FireRunWake(context.Context, rest.FireRunWakeRequestObject) (rest.FireRunWakeResponseObject, error) {
	return nil, nil
}

func (stubServer) ListPendingRunWakes(context.Context, rest.ListPendingRunWakesRequestObject) (rest.ListPendingRunWakesResponseObject, error) {
	return nil, nil
}

func (stubServer) ListThreadWakes(context.Context, rest.ListThreadWakesRequestObject) (rest.ListThreadWakesResponseObject, error) {
	return nil, nil
}

func (stubServer) RecoverRunWake(context.Context, rest.RecoverRunWakeRequestObject) (rest.RecoverRunWakeResponseObject, error) {
	return nil, nil
}

func (stubServer) GetChannelTeam(context.Context, rest.GetChannelTeamRequestObject) (rest.GetChannelTeamResponseObject, error) {
	return nil, nil
}

func (stubServer) EnableChannelTeam(context.Context, rest.EnableChannelTeamRequestObject) (rest.EnableChannelTeamResponseObject, error) {
	return nil, nil
}

func (stubServer) DisableChannelTeam(context.Context, rest.DisableChannelTeamRequestObject) (rest.DisableChannelTeamResponseObject, error) {
	return nil, nil
}

func (stubServer) AddTeamMember(context.Context, rest.AddTeamMemberRequestObject) (rest.AddTeamMemberResponseObject, error) {
	return nil, nil
}

func (stubServer) RemoveTeamMember(context.Context, rest.RemoveTeamMemberRequestObject) (rest.RemoveTeamMemberResponseObject, error) {
	return nil, nil
}

func (stubServer) StopChannelTeam(context.Context, rest.StopChannelTeamRequestObject) (rest.StopChannelTeamResponseObject, error) {
	return nil, nil
}

func (stubServer) SetChannelAutonomousRuns(context.Context, rest.SetChannelAutonomousRunsRequestObject) (rest.SetChannelAutonomousRunsResponseObject, error) {
	return nil, nil
}

func (stubServer) InterviewAgent(context.Context, rest.InterviewAgentRequestObject) (rest.InterviewAgentResponseObject, error) {
	return nil, nil
}

func (stubServer) AnswerAgentInterview(context.Context, rest.AnswerAgentInterviewRequestObject) (rest.AnswerAgentInterviewResponseObject, error) {
	return nil, nil
}

func (stubServer) ListAgentTemplates(context.Context, rest.ListAgentTemplatesRequestObject) (rest.ListAgentTemplatesResponseObject, error) {
	return nil, nil
}

func (stubServer) ListAgentSessions(context.Context, rest.ListAgentSessionsRequestObject) (rest.ListAgentSessionsResponseObject, error) {
	return nil, nil
}

func (stubServer) ResetAgentSession(context.Context, rest.ResetAgentSessionRequestObject) (rest.ResetAgentSessionResponseObject, error) {
	return nil, nil
}

func (stubServer) BindAgentSession(context.Context, rest.BindAgentSessionRequestObject) (rest.BindAgentSessionResponseObject, error) {
	return nil, nil
}

func (stubServer) ReportAgentSession(context.Context, rest.ReportAgentSessionRequestObject) (rest.ReportAgentSessionResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateMessage(context.Context, rest.UpdateMessageRequestObject) (rest.UpdateMessageResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteMessage(context.Context, rest.DeleteMessageRequestObject) (rest.DeleteMessageResponseObject, error) {
	return nil, nil
}

func (stubServer) ListMessageRevisions(context.Context, rest.ListMessageRevisionsRequestObject) (rest.ListMessageRevisionsResponseObject, error) {
	return nil, nil
}

func (stubServer) AddReaction(context.Context, rest.AddReactionRequestObject) (rest.AddReactionResponseObject, error) {
	return nil, nil
}

func (stubServer) RemoveReaction(context.Context, rest.RemoveReactionRequestObject) (rest.RemoveReactionResponseObject, error) {
	return nil, nil
}

func (stubServer) ListReactions(context.Context, rest.ListReactionsRequestObject) (rest.ListReactionsResponseObject, error) {
	return nil, nil
}

func (stubServer) PinMessage(context.Context, rest.PinMessageRequestObject) (rest.PinMessageResponseObject, error) {
	return nil, nil
}

func (stubServer) UnpinMessage(context.Context, rest.UnpinMessageRequestObject) (rest.UnpinMessageResponseObject, error) {
	return nil, nil
}

func (stubServer) ListPins(context.Context, rest.ListPinsRequestObject) (rest.ListPinsResponseObject, error) {
	return nil, nil
}

func (stubServer) ListMyReadStates(context.Context, rest.ListMyReadStatesRequestObject) (rest.ListMyReadStatesResponseObject, error) {
	return nil, nil
}

func (stubServer) PutReadState(context.Context, rest.PutReadStateRequestObject) (rest.PutReadStateResponseObject, error) {
	return nil, nil
}

func (stubServer) MarkThreadUnread(context.Context, rest.MarkThreadUnreadRequestObject) (rest.MarkThreadUnreadResponseObject, error) {
	return nil, nil
}

func (stubServer) PutThreadDraft(context.Context, rest.PutThreadDraftRequestObject) (rest.PutThreadDraftResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteThreadDraft(context.Context, rest.DeleteThreadDraftRequestObject) (rest.DeleteThreadDraftResponseObject, error) {
	return nil, nil
}

func (stubServer) PutChannelDraft(context.Context, rest.PutChannelDraftRequestObject) (rest.PutChannelDraftResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteChannelDraft(context.Context, rest.DeleteChannelDraftRequestObject) (rest.DeleteChannelDraftResponseObject, error) {
	return nil, nil
}

func (stubServer) ListMyDrafts(context.Context, rest.ListMyDraftsRequestObject) (rest.ListMyDraftsResponseObject, error) {
	return nil, nil
}

func (stubServer) ListMySettings(context.Context, rest.ListMySettingsRequestObject) (rest.ListMySettingsResponseObject, error) {
	return nil, nil
}

func (stubServer) PutMySetting(context.Context, rest.PutMySettingRequestObject) (rest.PutMySettingResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteMySetting(context.Context, rest.DeleteMySettingRequestObject) (rest.DeleteMySettingResponseObject, error) {
	return nil, nil
}

func (stubServer) ListMyNotificationPreferences(context.Context, rest.ListMyNotificationPreferencesRequestObject) (rest.ListMyNotificationPreferencesResponseObject, error) {
	return nil, nil
}

func (stubServer) PutNotificationPreference(context.Context, rest.PutNotificationPreferenceRequestObject) (rest.PutNotificationPreferenceResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteNotificationPreference(context.Context, rest.DeleteNotificationPreferenceRequestObject) (rest.DeleteNotificationPreferenceResponseObject, error) {
	return nil, nil
}

func (stubServer) ListMyQuietHours(context.Context, rest.ListMyQuietHoursRequestObject) (rest.ListMyQuietHoursResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateQuietHoursRule(context.Context, rest.CreateQuietHoursRuleRequestObject) (rest.CreateQuietHoursRuleResponseObject, error) {
	return nil, nil
}

func (stubServer) PutQuietHoursRule(context.Context, rest.PutQuietHoursRuleRequestObject) (rest.PutQuietHoursRuleResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteQuietHoursRule(context.Context, rest.DeleteQuietHoursRuleRequestObject) (rest.DeleteQuietHoursRuleResponseObject, error) {
	return nil, nil
}

func (stubServer) GetMySidebar(context.Context, rest.GetMySidebarRequestObject) (rest.GetMySidebarResponseObject, error) {
	return nil, nil
}

func (stubServer) ListEvents(context.Context, rest.ListEventsRequestObject) (rest.ListEventsResponseObject, error) {
	return nil, nil
}

func (stubServer) GetSnapshot(context.Context, rest.GetSnapshotRequestObject) (rest.GetSnapshotResponseObject, error) {
	return nil, nil
}

func (stubServer) SetThreadTags(context.Context, rest.SetThreadTagsRequestObject) (rest.SetThreadTagsResponseObject, error) {
	return nil, nil
}

func (stubServer) IssueHostPairingCode(context.Context, rest.IssueHostPairingCodeRequestObject) (rest.IssueHostPairingCodeResponseObject, error) {
	return nil, nil
}

func (stubServer) PairHost(context.Context, rest.PairHostRequestObject) (rest.PairHostResponseObject, error) {
	return nil, nil
}

func (stubServer) ConfirmHost(context.Context, rest.ConfirmHostRequestObject) (rest.ConfirmHostResponseObject, error) {
	return nil, nil
}

func (stubServer) ListHosts(context.Context, rest.ListHostsRequestObject) (rest.ListHostsResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateHost(context.Context, rest.CreateHostRequestObject) (rest.CreateHostResponseObject, error) {
	return nil, nil
}

func (stubServer) GetHost(context.Context, rest.GetHostRequestObject) (rest.GetHostResponseObject, error) {
	return nil, nil
}

func (stubServer) OpenTerminalSession(context.Context, rest.OpenTerminalSessionRequestObject) (rest.OpenTerminalSessionResponseObject, error) {
	return nil, nil
}

func (stubServer) AttachTerminalSession(context.Context, rest.AttachTerminalSessionRequestObject) (rest.AttachTerminalSessionResponseObject, error) {
	return nil, nil
}

func (stubServer) ListTerminalSessions(context.Context, rest.ListTerminalSessionsRequestObject) (rest.ListTerminalSessionsResponseObject, error) {
	return nil, nil
}

func (stubServer) GetTerminalSession(context.Context, rest.GetTerminalSessionRequestObject) (rest.GetTerminalSessionResponseObject, error) {
	return nil, nil
}

func (stubServer) CloseTerminalSession(context.Context, rest.CloseTerminalSessionRequestObject) (rest.CloseTerminalSessionResponseObject, error) {
	return nil, nil
}

func (stubServer) ListComputerDesktops(context.Context, rest.ListComputerDesktopsRequestObject) (rest.ListComputerDesktopsResponseObject, error) {
	return nil, nil
}

func (stubServer) OpenComputerSession(context.Context, rest.OpenComputerSessionRequestObject) (rest.OpenComputerSessionResponseObject, error) {
	return nil, nil
}

func (stubServer) ListComputerSessions(context.Context, rest.ListComputerSessionsRequestObject) (rest.ListComputerSessionsResponseObject, error) {
	return nil, nil
}

func (stubServer) StopComputerSession(context.Context, rest.StopComputerSessionRequestObject) (rest.StopComputerSessionResponseObject, error) {
	return nil, nil
}

func (stubServer) DisableComputerDevice(context.Context, rest.DisableComputerDeviceRequestObject) (rest.DisableComputerDeviceResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateHost(context.Context, rest.UpdateHostRequestObject) (rest.UpdateHostResponseObject, error) {
	return nil, nil
}

func (stubServer) SetHostState(context.Context, rest.SetHostStateRequestObject) (rest.SetHostStateResponseObject, error) {
	return nil, nil
}

func (stubServer) SetHostLlmCredentials(context.Context, rest.SetHostLlmCredentialsRequestObject) (rest.SetHostLlmCredentialsResponseObject, error) {
	return nil, nil
}

func (stubServer) SendHeartbeat(context.Context, rest.SendHeartbeatRequestObject) (rest.SendHeartbeatResponseObject, error) {
	return nil, nil
}

func (stubServer) Search(context.Context, rest.SearchRequestObject) (rest.SearchResponseObject, error) {
	return nil, nil
}

func (stubServer) SearchThreadTitles(context.Context, rest.SearchThreadTitlesRequestObject) (rest.SearchThreadTitlesResponseObject, error) {
	return nil, nil
}

func (stubServer) AssistSearch(context.Context, rest.AssistSearchRequestObject) (rest.AssistSearchResponseObject, error) {
	return nil, nil
}

func (stubServer) AnswerSearchAssist(context.Context, rest.AnswerSearchAssistRequestObject) (rest.AnswerSearchAssistResponseObject, error) {
	return nil, nil
}

func (stubServer) ListAgents(context.Context, rest.ListAgentsRequestObject) (rest.ListAgentsResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateAgent(context.Context, rest.CreateAgentRequestObject) (rest.CreateAgentResponseObject, error) {
	return nil, nil
}

func (stubServer) GetAgent(context.Context, rest.GetAgentRequestObject) (rest.GetAgentResponseObject, error) {
	return nil, nil
}

func (stubServer) GetAgentTriggerers(context.Context, rest.GetAgentTriggerersRequestObject) (rest.GetAgentTriggerersResponseObject, error) {
	return nil, nil
}

func (stubServer) GetConsumerState(context.Context, rest.GetConsumerStateRequestObject) (rest.GetConsumerStateResponseObject, error) {
	return nil, nil
}

func (stubServer) PollAgentEvents(context.Context, rest.PollAgentEventsRequestObject) (rest.PollAgentEventsResponseObject, error) {
	return nil, nil
}

func (stubServer) AckAgentEvents(context.Context, rest.AckAgentEventsRequestObject) (rest.AckAgentEventsResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateAgent(context.Context, rest.UpdateAgentRequestObject) (rest.UpdateAgentResponseObject, error) {
	return nil, nil
}

func (stubServer) DisableAgent(context.Context, rest.DisableAgentRequestObject) (rest.DisableAgentResponseObject, error) {
	return nil, nil
}

func (stubServer) EnableAgent(context.Context, rest.EnableAgentRequestObject) (rest.EnableAgentResponseObject, error) {
	return nil, nil
}

func (stubServer) SetAgentBillingMode(context.Context, rest.SetAgentBillingModeRequestObject) (rest.SetAgentBillingModeResponseObject, error) {
	return nil, nil
}

func (stubServer) SetAllAgentsBillingMode(context.Context, rest.SetAllAgentsBillingModeRequestObject) (rest.SetAllAgentsBillingModeResponseObject, error) {
	return nil, nil
}

func (stubServer) SetCredentialHolder(context.Context, rest.SetCredentialHolderRequestObject) (rest.SetCredentialHolderResponseObject, error) {
	return nil, nil
}

func (stubServer) SetAgentToolClass(context.Context, rest.SetAgentToolClassRequestObject) (rest.SetAgentToolClassResponseObject, error) {
	return nil, nil
}

func (stubServer) GetConsoleSession(context.Context, rest.GetConsoleSessionRequestObject) (rest.GetConsoleSessionResponseObject, error) {
	return nil, nil
}

func (stubServer) EndViewAs(context.Context, rest.EndViewAsRequestObject) (rest.EndViewAsResponseObject, error) {
	return nil, nil
}

func (stubServer) StartViewAs(context.Context, rest.StartViewAsRequestObject) (rest.StartViewAsResponseObject, error) {
	return nil, nil
}

func (stubServer) StepUpWithPassword(context.Context, rest.StepUpWithPasswordRequestObject) (rest.StepUpWithPasswordResponseObject, error) {
	return nil, nil
}

func (stubServer) SubmitCspReport(context.Context, rest.SubmitCspReportRequestObject) (rest.SubmitCspReportResponseObject, error) {
	return nil, nil
}

func (stubServer) BeginStepUpOidcReauth(context.Context, rest.BeginStepUpOidcReauthRequestObject) (rest.BeginStepUpOidcReauthResponseObject, error) {
	return nil, nil
}

func (stubServer) CompleteStepUpOidcReauth(context.Context, rest.CompleteStepUpOidcReauthRequestObject) (rest.CompleteStepUpOidcReauthResponseObject, error) {
	return nil, nil
}

func (stubServer) LoginWithPassword(context.Context, rest.LoginWithPasswordRequestObject) (rest.LoginWithPasswordResponseObject, error) {
	return nil, nil
}

func (stubServer) SetMyLocalCredential(context.Context, rest.SetMyLocalCredentialRequestObject) (rest.SetMyLocalCredentialResponseObject, error) {
	return nil, nil
}

func (stubServer) SubmitClientMetrics(context.Context, rest.SubmitClientMetricsRequestObject) (rest.SubmitClientMetricsResponseObject, error) {
	return nil, nil
}

func (stubServer) GetStatsLive(context.Context, rest.GetStatsLiveRequestObject) (rest.GetStatsLiveResponseObject, error) {
	return nil, nil
}

func (stubServer) GetStatsTimeline(context.Context, rest.GetStatsTimelineRequestObject) (rest.GetStatsTimelineResponseObject, error) {
	return nil, nil
}

func (stubServer) GetStatsSlo(context.Context, rest.GetStatsSloRequestObject) (rest.GetStatsSloResponseObject, error) {
	return nil, nil
}

func (stubServer) GetStatsBackends(context.Context, rest.GetStatsBackendsRequestObject) (rest.GetStatsBackendsResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateUpload(context.Context, rest.CreateUploadRequestObject) (rest.CreateUploadResponseObject, error) {
	return nil, nil
}

func (stubServer) UploadPart(context.Context, rest.UploadPartRequestObject) (rest.UploadPartResponseObject, error) {
	return nil, nil
}

func (stubServer) GetUpload(context.Context, rest.GetUploadRequestObject) (rest.GetUploadResponseObject, error) {
	return nil, nil
}

func (stubServer) CompleteUpload(context.Context, rest.CompleteUploadRequestObject) (rest.CompleteUploadResponseObject, error) {
	return nil, nil
}

func (stubServer) AbortUpload(context.Context, rest.AbortUploadRequestObject) (rest.AbortUploadResponseObject, error) {
	return nil, nil
}

func (stubServer) GetFile(context.Context, rest.GetFileRequestObject) (rest.GetFileResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteFile(context.Context, rest.DeleteFileRequestObject) (rest.DeleteFileResponseObject, error) {
	return nil, nil
}

func (stubServer) DownloadFile(context.Context, rest.DownloadFileRequestObject) (rest.DownloadFileResponseObject, error) {
	return nil, nil
}

func (stubServer) DownloadThumbnail(context.Context, rest.DownloadThumbnailRequestObject) (rest.DownloadThumbnailResponseObject, error) {
	return nil, nil
}

func (stubServer) CreateFileTicket(context.Context, rest.CreateFileTicketRequestObject) (rest.CreateFileTicketResponseObject, error) {
	return nil, nil
}

func (stubServer) GetTranscript(context.Context, rest.GetTranscriptRequestObject) (rest.GetTranscriptResponseObject, error) {
	return nil, nil
}

func (stubServer) RequestTranscription(context.Context, rest.RequestTranscriptionRequestObject) (rest.RequestTranscriptionResponseObject, error) {
	return nil, nil
}

func (stubServer) SubmitTranscript(context.Context, rest.SubmitTranscriptRequestObject) (rest.SubmitTranscriptResponseObject, error) {
	return nil, nil
}

func (stubServer) RegisterPush(context.Context, rest.RegisterPushRequestObject) (rest.RegisterPushResponseObject, error) {
	return nil, nil
}

func (stubServer) UnregisterPush(context.Context, rest.UnregisterPushRequestObject) (rest.UnregisterPushResponseObject, error) {
	return nil, nil
}

func (stubServer) GetPushPreview(context.Context, rest.GetPushPreviewRequestObject) (rest.GetPushPreviewResponseObject, error) {
	return nil, nil
}

func (stubServer) SetMyAvatar(context.Context, rest.SetMyAvatarRequestObject) (rest.SetMyAvatarResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteMyAvatar(context.Context, rest.DeleteMyAvatarRequestObject) (rest.DeleteMyAvatarResponseObject, error) {
	return nil, nil
}

func (stubServer) UploadBrandingLogo(context.Context, rest.UploadBrandingLogoRequestObject) (rest.UploadBrandingLogoResponseObject, error) {
	return nil, nil
}

func (stubServer) GetBrandingLogo(context.Context, rest.GetBrandingLogoRequestObject) (rest.GetBrandingLogoResponseObject, error) {
	return nil, nil
}

func (stubServer) DeleteBrandingLogo(context.Context, rest.DeleteBrandingLogoRequestObject) (rest.DeleteBrandingLogoResponseObject, error) {
	return nil, nil
}

// TestRealTable_Enabled pins the enabled operations (P-04) with action and rate-limit class
// (AZ-P1): the three device reads of M1-33, the ten people, owner and self operations of M1-31
// and the JWKS and the rotation of the signing keys (M1-32), the sessions (M1-34), the step-up
// (M1-35), the providers and credentials (M1-36), the API tokens (M1-44), the audit log (M1-50),
// the enrollment codes (M1-37), the device approval and pairing (M1-38), the passkeys (M1-40),
// the OIDC login (M1-41), the trusted header login (M1-43), the revocations (M1-45), the host
// records (M2-39), the local accounts (M1-39), the nine app operations (M2-24), sending (M1-56),
// editing and deleting (M1-58), the preferences (M3-18), the client metrics (M4-31), the agent
// sessions (M2-12), the upload sessions with getFile (M3-03), the downloads, tickets and
// transcripts (M3-05), the avatar and logo operations (M3-10) and the push registrations and
// preview (M3-22). A handler
// ticket that enables an operation changes this test together with
// api/operations.yaml.
func TestRealTable_Enabled(t *testing.T) {
	type entry struct{ pattern, action, class string }
	want := map[string]entry{
		"getDevice":      {"GET /api/v1/devices/{device_id}", "device.list", "rl.read"},
		"createUpload":   {"POST /api/v1/channels/{channel_id}/uploads", "file.upload", "rl.upload"},
		"uploadPart":     {"PUT /api/v1/uploads/{file_id}/parts/{part_number}", "file.upload", "rl.upload"},
		"getUpload":      {"GET /api/v1/uploads/{file_id}", "file.upload", "rl.upload"},
		"completeUpload": {"POST /api/v1/uploads/{file_id}/complete", "file.upload", "rl.upload"},
		"abortUpload":    {"DELETE /api/v1/uploads/{file_id}", "file.delete", "rl.write"},
		"getFile":        {"GET /api/v1/files/{file_id}", "file.read", "rl.read"},
		// M3-08
		"deleteFile":           {"DELETE /api/v1/files/{file_id}", "file.delete", "rl.write"},
		"downloadFile":         {"GET /api/v1/files/{file_id}/content", "file.read", "rl.read"},
		"downloadThumbnail":    {"GET /api/v1/files/{file_id}/thumbnails/{variant}", "file.read", "rl.read"},
		"createFileTicket":     {"POST /api/v1/files/{file_id}/tickets", "file.read", "rl.read"},
		"registerPush":         {"POST /api/v1/me/devices/current/push-registrations", "push.register", "rl.write"},
		"unregisterPush":       {"DELETE /api/v1/push-registrations/{registration_id}", "push.unregister", "rl.write"},
		"getPushPreview":       {"GET /api/v1/push/preview", "message.read", "rl.read"},
		"getTranscript":        {"GET /api/v1/files/{file_id}/transcript", "file.read", "rl.read"},
		"requestTranscription": {"POST /api/v1/files/{file_id}/transcribe", "file.transcribe", "rl.upload"},
		"submitTranscript":     {"PUT /api/v1/files/{file_id}/transcript", "file.transcript.submit", "rl.agent_runtime"},
		"listMyDevices":        {"GET /api/v1/me/devices", "device.list", "rl.read"},
		"listUserDevices":      {"GET /api/v1/users/{user_id}/devices", "device.list", "rl.read"},
		"listUsers":            {"GET /api/v1/users", "user.read", "rl.read"},
		"createUser":           {"POST /api/v1/users", "user.create", "rl.admin"},
		"getUser":              {"GET /api/v1/users/{user_id}", "user.read", "rl.read"},
		"updateUser":           {"PATCH /api/v1/users/{user_id}", "user.update", "rl.admin"},
		"enableUser":           {"POST /api/v1/users/{user_id}/enable", "user.enable", "rl.admin"},
		"listOwners":           {"GET /api/v1/owners", "user.read", "rl.read"},
		"addOwner":             {"POST /api/v1/owners", "owner.add", "rl.admin"},
		"revokeOwner":          {"POST /api/v1/owners/{user_id}/revoke", "owner.remove", "rl.admin"},
		"getMe":                {"GET /api/v1/me", "self.read", "rl.read"},
		"updateMyProfile":      {"PATCH /api/v1/me/profile", "self.profile.update", "rl.write"},
		"getJwks":              {"GET /api/v1/instance/jwks", "instance.discovery.read", "rl.public_auth"},
		"rotateSigningKey":     {"POST /api/v1/signing-keys/rotate", "signing_key.rotate", "rl.admin"},
		// M3-10 (TestRoutesRegistered of the brief)
		"setMyAvatar":        {"PUT /api/v1/me/avatar", "self.profile.update", "rl.write"},
		"deleteMyAvatar":     {"DELETE /api/v1/me/avatar", "self.profile.update", "rl.write"},
		"uploadBrandingLogo": {"PUT /api/v1/instance/branding/logo", "instance.branding.update", "rl.admin"},
		"deleteBrandingLogo": {"DELETE /api/v1/instance/branding/logo", "instance.branding.update", "rl.admin"},
		"getBrandingLogo":    {"GET /api/v1/instance/branding/logo", "instance.discovery.read", "rl.public_auth"},
		// M1-34
		"refreshToken":           {"POST /api/v1/auth/token/refresh", "auth.token.refresh", "rl.public_auth"},
		"logout":                 {"POST /api/v1/auth/logout", "auth.logout", "rl.write"},
		"listMySessions":         {"GET /api/v1/me/sessions", "session.list", "rl.read"},
		"listUserSessions":       {"GET /api/v1/users/{user_id}/sessions", "session.list", "rl.read"},
		"createExtensionSession": {"POST /api/v1/me/sessions/extensions", "session.extension.create", "rl.write"},
		// M1-35
		"createStepUpChallenge":       {"POST /api/v1/auth/step-up/challenge", "auth.step_up", "rl.public_auth"},
		"completeStepUpWithDeviceKey": {"POST /api/v1/auth/step-up/device-key", "auth.step_up", "rl.public_auth"},
		// M1-36
		"listIdentityProviders":  {"GET /api/v1/identity-providers", "identity_provider.read", "rl.read"},
		"createIdentityProvider": {"POST /api/v1/identity-providers", "identity_provider.manage", "rl.admin"},
		"getIdentityProvider":    {"GET /api/v1/identity-providers/{provider_id}", "identity_provider.read", "rl.read"},
		"updateIdentityProvider": {"PATCH /api/v1/identity-providers/{provider_id}", "identity_provider.manage", "rl.admin"},
		"deleteIdentityProvider": {"DELETE /api/v1/identity-providers/{provider_id}", "identity_provider.manage", "rl.admin"},
		"getMyCredentials":       {"GET /api/v1/me/credentials", "identity.read", "rl.read"},
		"getUserCredentials":     {"GET /api/v1/users/{user_id}/credentials", "identity.read", "rl.read"},
		"unlinkIdentity":         {"DELETE /api/v1/users/{user_id}/identities/{identity_id}", "identity.unlink", "rl.admin"},
		// M1-44
		"listTokens":  {"GET /api/v1/principals/{principal_id}/tokens", "token.list", "rl.read"},
		"createToken": {"POST /api/v1/principals/{principal_id}/tokens", "token.create", "rl.admin"},
		"revokeToken": {"DELETE /api/v1/tokens/{token_id}", "token.revoke", "rl.admin"},
		// M1-48
		"listGroups":        {"GET /api/v1/groups", "group.read", "rl.read"},
		"createGroup":       {"POST /api/v1/groups", "group.create", "rl.admin"},
		"getGroup":          {"GET /api/v1/groups/{group_id}", "group.read", "rl.read"},
		"updateGroup":       {"PATCH /api/v1/groups/{group_id}", "group.update", "rl.admin"},
		"deleteGroup":       {"DELETE /api/v1/groups/{group_id}", "group.delete", "rl.admin"},
		"listGroupMembers":  {"GET /api/v1/groups/{group_id}/members", "group.read", "rl.read"},
		"addGroupMember":    {"POST /api/v1/groups/{group_id}/members", "group.member.add", "rl.admin"},
		"removeGroupMember": {"DELETE /api/v1/groups/{group_id}/members/{user_id}", "group.member.remove", "rl.admin"},
		"extendGroupMember": {"POST /api/v1/groups/{group_id}/members/{user_id}/extend", "group.member.extend", "rl.admin"},
		"listGrants":        {"GET /api/v1/grants", "grant.read", "rl.read"},
		"createGrant":       {"POST /api/v1/grants", "grant.create", "rl.admin"},
		"getGrant":          {"GET /api/v1/grants/{grant_id}", "grant.read", "rl.read"},
		// M1-49
		"explainSpaceAccess":   {"GET /api/v1/spaces/{space_id}/access", "access.explain", "rl.read"},
		"explainChannelAccess": {"GET /api/v1/channels/{channel_id}/access", "access.explain", "rl.read"},
		"previewGrant":         {"POST /api/v1/grants/preview", "access.preview", "rl.admin"},
		"viewAsUser":           {"GET /api/v1/users/{user_id}/view-as", "access.view_as", "rl.admin"},
		"revokeGrant":          {"POST /api/v1/grants/{grant_id}/revoke", "grant.revoke", "rl.admin"},
		// M6-07
		"listPermissionHints": {"GET /api/v1/access/hints", "access.hints.read", "rl.read"},
		"listExpiringAccess":  {"GET /api/v1/access/expiring", "access.hints.read", "rl.read"},
		// M1-51
		"listAgents":              {"GET /api/v1/agents", "agent.read", "rl.read"},
		"createAgent":             {"POST /api/v1/agents", "agent.create", "rl.admin"},
		"getAgent":                {"GET /api/v1/agents/{agent_id}", "agent.read", "rl.read"},
		"updateAgent":             {"PATCH /api/v1/agents/{agent_id}", "agent.update", "rl.admin"},
		"disableAgent":            {"POST /api/v1/agents/{agent_id}/disable", "agent.disable", "rl.admin"},
		"enableAgent":             {"POST /api/v1/agents/{agent_id}/enable", "agent.enable", "rl.admin"},
		"setAgentBillingMode":     {"PUT /api/v1/agents/{agent_id}/billing-mode", "agent.billing_mode.set", "rl.admin"},
		"setAllAgentsBillingMode": {"PUT /api/v1/instance/agent-billing-mode", "agent.billing_mode.set_all", "rl.admin"},
		"setCredentialHolder":     {"PUT /api/v1/agents/{agent_id}/credential-holder", "agent.credential_holder.set", "rl.admin"},
		"setAgentToolClass":       {"PUT /api/v1/agents/{agent_id}/tool-class", "agent.tool_class.set", "rl.admin"},
		// M4-44
		"listAgentProjectFolders": {"GET /api/v1/agents/{agent_id}/project-folders", "agent.project_folders.read", "rl.read"},
		// A1-02
		"getAgentDefinition":          {"GET /api/v1/agents/{agent_id}/definition", "agent.definition.read", "rl.read"},
		"listAgentDefinitionVersions": {"GET /api/v1/agents/{agent_id}/definition/versions", "agent.definition.read", "rl.read"},
		"putAgentDefinition":          {"PUT /api/v1/agents/{agent_id}/definition", "agent.update", "rl.admin"},
		// A1-03
		"setAgentHost":          {"PUT /api/v1/agents/{agent_id}/host", "agent.host.set", "rl.admin"},
		"listHostedAgents":      {"GET /api/v1/agents/me/hosted", "agent.hosted.list", "rl.agent_runtime"},
		"issueHostedAgentToken": {"POST /api/v1/agents/me/hosted/{agent_id}/token", "agent.hosted_token.issue", "rl.agent_runtime"},
		// A1-07
		"interviewAgent":       {"POST /api/v1/agents/interview", "agent.interview", "rl.trigger"},
		"answerAgentInterview": {"POST /api/v1/agent-interview-requests/{request_id}/answer", "agent.interview.respond", "rl.agent_runtime"},
		// A1-06
		"listAgentTemplates": {"GET /api/v1/agent-templates", "agent.templates.read", "rl.read"},
		// M2-07
		"getConsumerState": {"GET /api/v1/agents/me/consumers/{consumer}", "agent.events.consume", "rl.agent_runtime"},
		"pollAgentEvents":  {"GET /api/v1/agents/me/consumers/{consumer}/events", "agent.events.consume", "rl.agent_runtime"},
		"ackAgentEvents":   {"POST /api/v1/agents/me/consumers/{consumer}/ack", "agent.events.consume", "rl.agent_runtime"},
		// M1-45
		"disableUser":   {"POST /api/v1/users/{user_id}/disable", "user.disable", "rl.admin"},
		"revokeDevice":  {"POST /api/v1/devices/{device_id}/revoke", "device.revoke", "rl.admin"},
		"revokeSession": {"POST /api/v1/sessions/{session_id}/revoke", "session.revoke", "rl.admin"},
		// M1-50
		"listAuditEvents":   {"GET /api/v1/audit/events", "audit.read", "rl.admin"},
		"exportAuditEvents": {"GET /api/v1/audit/export", "audit.read", "rl.admin"},
		"verifyAuditChain":  {"POST /api/v1/audit/verify", "audit.verify", "rl.admin"},
		// M1-37
		"redeemEnrollmentCode": {"POST /api/v1/auth/enroll/redeem", "auth.login.complete", "rl.public_auth"},
		"createEnrollmentCode": {"POST /api/v1/users/{user_id}/enrollment-codes", "user.update", "rl.admin"},
		// M1-38
		"approveDevice":   {"POST /api/v1/devices/{device_id}/approve", "device.approve", "rl.admin"},
		"approvePairing":  {"POST /api/v1/me/devices/pairings", "device.approve", "rl.admin"},
		"beginPairing":    {"POST /api/v1/auth/pairing/begin", "auth.login.begin", "rl.public_auth"},
		"completePairing": {"POST /api/v1/auth/pairing/complete", "auth.login.complete", "rl.public_auth"},
		// M1-39
		"loginWithPassword":    {"POST /api/v1/auth/password/login", "auth.login.complete", "rl.public_auth"},
		"setMyLocalCredential": {"PUT /api/v1/me/local-credential", "local_credential.set", "rl.admin"},
		// M1-46
		"getDiscovery":         {"GET /api/v1/instance/discovery", "instance.discovery.read", "rl.public_auth"},
		"getInstance":          {"GET /api/v1/instance", "instance.read", "rl.read"},
		"listInstanceSettings": {"GET /api/v1/instance/settings", "instance.settings.read", "rl.read"},
		"putInstanceSetting":   {"PUT /api/v1/instance/settings/{key}", "instance.settings.update", "rl.admin"},
		"updateBranding":       {"PUT /api/v1/instance/branding", "instance.branding.update", "rl.admin"},
		"getProblemType":       {"GET /api/v1/problems/{code}", "instance.discovery.read", "rl.public_auth"},
		// M1-40
		"beginPasskeyLogin":           {"POST /api/v1/auth/passkey/begin", "auth.login.begin", "rl.public_auth"},
		"completePasskeyLogin":        {"POST /api/v1/auth/passkey/complete", "auth.login.complete", "rl.public_auth"},
		"beginEnrollment":             {"POST /api/v1/auth/enroll/begin", "auth.login.begin", "rl.public_auth"},
		"completeEnrollment":          {"POST /api/v1/auth/enroll/complete", "auth.login.complete", "rl.public_auth"},
		"beginPasskeyRegistration":    {"POST /api/v1/me/passkeys/begin", "passkey.register", "rl.admin"},
		"completePasskeyRegistration": {"POST /api/v1/me/passkeys/complete", "passkey.register", "rl.admin"},
		"revokePasskey":               {"DELETE /api/v1/users/{user_id}/passkeys/{passkey_id}", "passkey.revoke", "rl.admin"},
		"completeStepUpWithPasskey":   {"POST /api/v1/auth/step-up/passkey", "auth.step_up", "rl.public_auth"},
		// M1-41
		"beginOidcLogin":       {"POST /api/v1/auth/oidc/begin", "auth.login.begin", "rl.public_auth"},
		"handleOidcCallback":   {"GET /api/v1/auth/oidc/callback", "auth.login.begin", "rl.public_auth"},
		"completeOidcLogin":    {"POST /api/v1/auth/oidc/complete", "auth.login.complete", "rl.public_auth"},
		"beginIdentityLink":    {"POST /api/v1/me/identities/begin", "identity.link", "rl.admin"},
		"completeIdentityLink": {"POST /api/v1/me/identities/complete", "identity.link", "rl.admin"},
		// M1-43
		"loginWithTrustedHeader": {"POST /api/v1/auth/trusted-header/login", "auth.login.complete", "rl.public_auth"},
		// M1-47
		"listFeatureFlags": {"GET /api/v1/feature-flags", "feature_flag.read", "rl.read"},
		"putFeatureFlag":   {"PUT /api/v1/feature-flags/{key}", "feature_flag.update", "rl.admin"},
		// M1-52
		"listSpaces":        {"GET /api/v1/spaces", "space.read", "rl.read"},
		"createSpace":       {"POST /api/v1/spaces", "space.create", "rl.admin"},
		"getSpace":          {"GET /api/v1/spaces/{space_id}", "space.read", "rl.read"},
		"updateSpace":       {"PATCH /api/v1/spaces/{space_id}", "space.update", "rl.admin"},
		"moveSpace":         {"POST /api/v1/spaces/{space_id}/move", "space.reorder", "rl.admin"},
		"archiveSpace":      {"POST /api/v1/spaces/{space_id}/archive", "space.archive", "rl.admin"},
		"putMySidebarSpace": {"PUT /api/v1/me/sidebar/spaces/{space_id}", "sidebar.update", "rl.write"},
		// M4-51
		"putMySidebarChannel": {"PUT /api/v1/me/sidebar/channels/{channel_id}", "sidebar.update", "rl.write"},
		// M1-53
		"listSpaceChannels": {"GET /api/v1/spaces/{space_id}/channels", "channel.read", "rl.read"},
		"createChannel":     {"POST /api/v1/spaces/{space_id}/channels", "channel.create", "rl.admin"},
		"getChannel":        {"GET /api/v1/channels/{channel_id}", "channel.read", "rl.read"},
		"updateChannel":     {"PATCH /api/v1/channels/{channel_id}", "channel.update", "rl.admin"},
		"moveChannel":       {"POST /api/v1/channels/{channel_id}/move", "channel.reorder", "rl.admin"},
		"archiveChannel":    {"POST /api/v1/channels/{channel_id}/archive", "channel.archive", "rl.admin"},
		"listForumTags":     {"GET /api/v1/channels/{channel_id}/tags", "channel.read", "rl.read"},
		"createForumTag":    {"POST /api/v1/channels/{channel_id}/tags", "forum_tag.manage", "rl.admin"},
		"updateForumTag":    {"PATCH /api/v1/channels/{channel_id}/tags/{tag_id}", "forum_tag.manage", "rl.admin"},
		"moveForumTag":      {"POST /api/v1/channels/{channel_id}/tags/{tag_id}/move", "forum_tag.manage", "rl.admin"},
		"deleteForumTag":    {"DELETE /api/v1/channels/{channel_id}/tags/{tag_id}", "forum_tag.manage", "rl.admin"},
		// M1-54
		"setSpaceOperator":   {"PUT /api/v1/spaces/{space_id}/operator", "space.operator.set", "rl.admin"},
		"setChannelOperator": {"PUT /api/v1/channels/{channel_id}/operator", "channel.operator.set", "rl.admin"},
		// M1-55
		"listChannelThreads": {"GET /api/v1/channels/{channel_id}/threads", "thread.read", "rl.read"},
		"getThread":          {"GET /api/v1/threads/{thread_id}", "thread.read", "rl.read"},
		"setThreadTitle":     {"PUT /api/v1/threads/{thread_id}/title", "thread.title.update", "rl.write"},
		"closeThread":        {"POST /api/v1/threads/{thread_id}/close", "thread.close", "rl.write"},
		"reopenThread":       {"POST /api/v1/threads/{thread_id}/reopen", "thread.reopen", "rl.write"},
		"setThreadTags":      {"PUT /api/v1/threads/{thread_id}/tags", "thread.tags.set", "rl.write"},
		// M1-62
		"moveThread": {"POST /api/v1/threads/{thread_id}/move", "thread.move", "rl.admin"},

		// M2-39
		"listHosts":             {"GET /api/v1/hosts", "host.read", "rl.read"},
		"createHost":            {"POST /api/v1/hosts", "host.manage", "rl.admin"},
		"getHost":               {"GET /api/v1/hosts/{host_id}", "host.read", "rl.read"},
		"updateHost":            {"PATCH /api/v1/hosts/{host_id}", "host.manage", "rl.admin"},
		"setHostState":          {"POST /api/v1/hosts/{host_id}/state", "host.manage", "rl.admin"},
		"setHostLlmCredentials": {"PUT /api/v1/hosts/{host_id}/llm-credentials", "host.manage", "rl.admin"},
		// M2-41
		"issueHostPairingCode": {"POST /api/v1/hosts/{host_id}/pairing-code", "host.manage", "rl.admin"},
		"pairHost":             {"POST /api/v1/hosts/pair", "host.pair", "rl.public_auth"},
		"confirmHost":          {"POST /api/v1/hosts/{host_id}/confirm", "host.manage", "rl.admin"},
		// M2-24
		"listApps":           {"GET /api/v1/apps", "app.read", "rl.read"},
		"installApp":         {"POST /api/v1/apps", "app.install", "rl.admin"},
		"validateManifest":   {"POST /api/v1/app-manifests/validate", "app.read", "rl.read"},
		"getApp":             {"GET /api/v1/apps/{app_id}", "app.read", "rl.read"},
		"upgradeAppManifest": {"PUT /api/v1/apps/{app_id}/manifest", "app.install", "rl.admin"},
		"setAppScopes":       {"PUT /api/v1/apps/{app_id}/scopes", "app.scopes.update", "rl.admin"},
		"suspendApp":         {"POST /api/v1/apps/{app_id}/suspend", "app.suspend", "rl.admin"},
		"resumeApp":          {"POST /api/v1/apps/{app_id}/resume", "app.resume", "rl.admin"},
		"uninstallApp":       {"POST /api/v1/apps/{app_id}/uninstall", "app.uninstall", "rl.admin"},
		// M2-27
		"listIncomingWebhooks":          {"GET /api/v1/channels/{channel_id}/incoming-webhooks", "webhook_in.read", "rl.read"},
		"createIncomingWebhook":         {"POST /api/v1/channels/{channel_id}/incoming-webhooks", "webhook_in.create", "rl.admin"},
		"revokeIncomingWebhook":         {"DELETE /api/v1/incoming-webhooks/{webhook_id}", "webhook_in.revoke", "rl.admin"},
		"postIncomingWebhook":           {"POST /api/v1/hooks/{webhook_id}/{token}", "webhook_in.post", "rl.webhook_in"},
		"postIncomingWebhookWithBearer": {"POST /api/v1/hooks/{webhook_id}", "webhook_in.post", "rl.webhook_in"},

		// M1-56
		"createMessage":          {"POST /api/v1/threads/{thread_id}/messages", "message.create", "rl.message"},
		"createThread":           {"POST /api/v1/channels/{channel_id}/threads", "thread.create", "rl.message"},
		"listMyMentions":         {"GET /api/v1/me/mentions", "mention.list", "rl.read"},
		"listMyTemplates":        {"GET /api/v1/me/templates", "template.read", "rl.read"},
		"createPersonalTemplate": {"POST /api/v1/me/templates", "template.manage", "rl.write"},
		"listTemplates":          {"GET /api/v1/channels/{channel_id}/templates", "template.read", "rl.read"},
		"createChannelTemplate":  {"POST /api/v1/channels/{channel_id}/templates", "template.manage", "rl.write"},
		"updateTemplate":         {"PATCH /api/v1/templates/{template_id}", "template.manage", "rl.write"},
		"deleteTemplate":         {"DELETE /api/v1/templates/{template_id}", "template.manage", "rl.write"},
		// M1-57
		"listThreadMessages": {"GET /api/v1/threads/{thread_id}/messages", "thread.read", "rl.read"},
		"getMessage":         {"GET /api/v1/messages/{message_id}", "message.read", "rl.read"},
		"getRun":             {"GET /api/v1/runs/{run_id}", "run.read", "rl.read"},
		"listThreadRuns":     {"GET /api/v1/threads/{thread_id}/runs", "run.read", "rl.read"},
		"listRunSteps":       {"GET /api/v1/runs/{run_id}/steps", "run.read", "rl.read"},
		"listActiveRuns":     {"GET /api/v1/runs", "run.overview.read", "rl.read"},
		// F-LAUFHISTORIE
		"listRunHistory": {"GET /api/v1/run-history", "run.overview.read", "rl.read"},

		// M2-26
		"getWebhookKeys":           {"GET /api/v1/instance/webhook-keys", "instance.discovery.read", "rl.public_auth"},
		"listWebhookSubscriptions": {"GET /api/v1/apps/{app_id}/webhooks", "webhook_out.read", "rl.read"},
		// V1-01: the webhook transport of agents (09 section 4.2).
		"listAgentWebhookSubscriptions":  {"GET /api/v1/agents/{agent_id}/webhooks", "webhook_out.read", "rl.read"},
		"createAgentWebhookSubscription": {"POST /api/v1/agents/{agent_id}/webhooks", "webhook_out.manage", "rl.admin"},
		"createWebhookSubscription":      {"POST /api/v1/apps/{app_id}/webhooks", "webhook_out.manage", "rl.admin"},
		"updateWebhookSubscription":      {"PATCH /api/v1/webhooks/{subscription_id}", "webhook_out.manage", "rl.admin"},
		"deleteWebhookSubscription":      {"DELETE /api/v1/webhooks/{subscription_id}", "webhook_out.manage", "rl.admin"},
		"listWebhookDeliveries":          {"GET /api/v1/webhooks/{subscription_id}/deliveries", "webhook_out.read", "rl.read"},
		"redeliverWebhook":               {"POST /api/v1/webhook-deliveries/{delivery_id}/redeliver", "webhook_out.redeliver", "rl.admin"},

		// M2-09
		"startRun":             {"POST /api/v1/runs/{run_id}/start", "run.start", "rl.agent_runtime"},
		"resumeRun":            {"POST /api/v1/runs/{run_id}/resume", "run.start", "rl.agent_runtime"},
		"patchRun":             {"PATCH /api/v1/runs/{run_id}", "run.update", "rl.agent_runtime"},
		"renewInvocationToken": {"POST /api/v1/runs/{run_id}/invocation-token", "run.token.renew", "rl.agent_runtime"},
		"awaitRunInput":        {"POST /api/v1/runs/{run_id}/await-input", "run.finish", "rl.agent_runtime"},
		"finishRun":            {"POST /api/v1/runs/{run_id}/finish", "run.finish", "rl.agent_runtime"},
		"cancelRun":            {"POST /api/v1/runs/{run_id}/cancel", "run.cancel", "rl.trigger"},
		// M2-15
		"createInteraction":    {"POST /api/v1/components/{component_id}/interactions", "interaction.create", "rl.interaction"},
		"respondToInteraction": {"POST /api/v1/interactions/{interaction_id}/respond", "interaction.respond", "rl.agent_runtime"},
		"updateComponent":      {"PATCH /api/v1/components/{component_id}", "component.update", "rl.write"},
		// M8-03
		"listImports":        {"GET /api/v1/imports", "import.read", "rl.read"},
		"createImport":       {"POST /api/v1/imports", "import.manage", "rl.admin"},
		"getImport":          {"GET /api/v1/imports/{import_id}", "import.read", "rl.read"},
		"listImportItems":    {"GET /api/v1/imports/{import_id}/items", "import.read", "rl.read"},
		"startImport":        {"POST /api/v1/imports/{import_id}/start", "import.manage", "rl.admin"},
		"pauseImport":        {"POST /api/v1/imports/{import_id}/pause", "import.manage", "rl.admin"},
		"cancelImport":       {"POST /api/v1/imports/{import_id}/cancel", "import.manage", "rl.admin"},
		"completeImport":     {"POST /api/v1/imports/{import_id}/complete", "import.manage", "rl.admin"},
		"setImportLead":      {"PUT /api/v1/imports/{import_id}/leads", "import.manage", "rl.admin"},
		"applyImportBatch":   {"POST /api/v1/imports/{import_id}/batches", "import.apply", "rl.import"},
		"setImportCursor":    {"PUT /api/v1/imports/{import_id}/cursor", "import.apply", "rl.import"},
		"setChannelReadOnly": {"PUT /api/v1/channels/{channel_id}/read-only", "channel.read_only.set", "rl.admin"},
		// The wake-ups of stage AR (AR-04, docs/spec/09-agents.md 5.8.2) and the channel switch.
		"createRunWake":            {"POST /api/v1/runs/{run_id}/wakes", "run.wake.create", "rl.agent_runtime"},
		"recoverRunWake":           {"POST /api/v1/runs/{run_id}/wakes/recover", "run.wake.recover", "rl.agent_runtime"},
		"checkRunLaunch":           {"POST /api/v1/runs/{run_id}/launch-check", "run.launch.check", "rl.agent_runtime"},
		"listPendingRunWakes":      {"GET /api/v1/agents/me/wakes", "run.wake.list_pending", "rl.agent_runtime"},
		"checkRunWake":             {"POST /api/v1/wakes/{wake_id}/check", "run.wake.check", "rl.agent_runtime"},
		"fireRunWake":              {"POST /api/v1/wakes/{wake_id}/fire", "run.wake.fire", "rl.agent_runtime"},
		"cancelRunWake":            {"POST /api/v1/wakes/{wake_id}/cancel", "run.wake.cancel", "rl.write"},
		"listThreadWakes":          {"GET /api/v1/threads/{thread_id}/wakes", "run.wake.read", "rl.read"},
		"setChannelAutonomousRuns": {"PUT /api/v1/channels/{channel_id}/autonomous-runs", "channel.autonomous_runs.set", "rl.write"},
		// M2-12
		"listAgentSessions":  {"GET /api/v1/threads/{thread_id}/agent-sessions", "agent_session.read", "rl.read"},
		"resetAgentSession":  {"POST /api/v1/threads/{thread_id}/agent-sessions/reset", "agent_session.reset", "rl.trigger"},
		"bindAgentSession":   {"POST /api/v1/threads/{thread_id}/agent-sessions/bind", "agent_session.bind", "rl.trigger"},
		"reportAgentSession": {"POST /api/v1/threads/{thread_id}/agent-sessions/report", "agent_session.report", "rl.agent_runtime"},
		// M8-11
		"createImportFile":     {"POST /api/v1/imports/{import_id}/files", "import.apply", "rl.import"},
		"uploadImportFilePart": {"PUT /api/v1/imports/{import_id}/files/{file_id}/parts/{part_number}", "import.apply", "rl.import"},
		"completeImportFile":   {"POST /api/v1/imports/{import_id}/files/{file_id}/complete", "import.apply", "rl.import"},
		// M1-58
		"updateMessage":        {"PATCH /api/v1/messages/{message_id}", "message.update", "rl.message"},
		"deleteMessage":        {"DELETE /api/v1/messages/{message_id}", "message.delete", "rl.message"},
		"listMessageRevisions": {"GET /api/v1/messages/{message_id}/revisions", "message.revisions.read", "rl.read"},
		// M1-59
		"addReaction":    {"PUT /api/v1/messages/{message_id}/reactions/{emoji}", "reaction.add", "rl.write"},
		"removeReaction": {"DELETE /api/v1/messages/{message_id}/reactions/{emoji}", "reaction.remove", "rl.write"},
		"listReactions":  {"GET /api/v1/messages/{message_id}/reactions", "message.read", "rl.read"},
		"pinMessage":     {"PUT /api/v1/messages/{message_id}/pin", "pin.create", "rl.write"},
		"unpinMessage":   {"DELETE /api/v1/messages/{message_id}/pin", "pin.delete", "rl.write"},
		"listPins":       {"GET /api/v1/threads/{thread_id}/pins", "thread.read", "rl.read"},
		// M1-61
		"listMyReadStates":   {"GET /api/v1/me/read-states", "settings.read", "rl.read"},
		"putReadState":       {"PUT /api/v1/threads/{thread_id}/read-state", "read_state.update", "rl.write"},
		"markThreadUnread":   {"POST /api/v1/threads/{thread_id}/read-state/mark-unread", "read_state.mark_unread", "rl.write"},
		"putThreadDraft":     {"PUT /api/v1/threads/{thread_id}/draft", "draft.write", "rl.write"},
		"deleteThreadDraft":  {"DELETE /api/v1/threads/{thread_id}/draft", "draft.write", "rl.write"},
		"putChannelDraft":    {"PUT /api/v1/channels/{channel_id}/draft", "draft.write", "rl.write"},
		"deleteChannelDraft": {"DELETE /api/v1/channels/{channel_id}/draft", "draft.write", "rl.write"},
		"listMyDrafts":       {"GET /api/v1/me/drafts", "draft.read", "rl.read"},
		"listMySettings":     {"GET /api/v1/me/settings", "settings.read", "rl.read"},
		"putMySetting":       {"PUT /api/v1/me/settings/{key}", "settings.update", "rl.write"},
		"deleteMySetting":    {"DELETE /api/v1/me/settings/{key}", "settings.update", "rl.write"},
		"getMySidebar":       {"GET /api/v1/me/sidebar", "settings.read", "rl.read"},
		// M1-63
		"listEvents":  {"GET /api/v1/events", "events.catch_up", "rl.read"},
		"getSnapshot": {"GET /api/v1/sync/snapshot", "sync.snapshot.read", "rl.read"},
		// M3-18
		"listMyNotificationPreferences": {"GET /api/v1/me/notification-preferences", "settings.read", "rl.read"},
		"putNotificationPreference":     {"PUT /api/v1/me/notification-preferences/{target_kind}/{target_id}", "notification_pref.update", "rl.write"},
		"deleteNotificationPreference":  {"DELETE /api/v1/me/notification-preferences/{target_kind}/{target_id}", "notification_pref.update", "rl.write"},
		"listMyQuietHours":              {"GET /api/v1/me/quiet-hours", "settings.read", "rl.read"},
		"createQuietHoursRule":          {"POST /api/v1/me/quiet-hours", "quiet_hours.update", "rl.write"},
		"putQuietHoursRule":             {"PUT /api/v1/me/quiet-hours/{rule_id}", "quiet_hours.update", "rl.write"},
		"deleteQuietHoursRule":          {"DELETE /api/v1/me/quiet-hours/{rule_id}", "quiet_hours.update", "rl.write"},
		// M2-02
		"getChannelBehavior":     {"GET /api/v1/channels/{channel_id}/behavior", "channel.behavior.read", "rl.read"},
		"putChannelBehavior":     {"PUT /api/v1/channels/{channel_id}/behavior", "channel.behavior.update", "rl.admin"},
		"listServedChannels":     {"GET /api/v1/agents/me/channels", "agent.config.read", "rl.read"},
		"getServedChannelConfig": {"GET /api/v1/agents/me/channels/{channel_id}/config", "agent.config.read", "rl.read"},
		// M4-31
		"submitClientMetrics": {"POST /api/v1/client-metrics", "client_metrics.submit", "rl.write"},
		// M2-03
		"putProjectBinding":    {"PUT /api/v1/channels/{channel_id}/project-binding", "channel.project.bind", "rl.admin"},
		"deleteProjectBinding": {"DELETE /api/v1/channels/{channel_id}/project-binding", "channel.project.bind", "rl.admin"},
		// M6-01
		"getConsoleSession":        {"GET /api/v1/console/session", "self.read", "rl.read"},
		"endViewAs":                {"DELETE /api/v1/console/session/view-as", "access.view_as.end", "rl.admin"},
		"startViewAs":              {"POST /api/v1/console/session/view-as", "access.view_as", "rl.admin"},
		"stepUpWithPassword":       {"POST /api/v1/auth/step-up/password", "auth.step_up", "rl.public_auth"},
		"beginStepUpOidcReauth":    {"POST /api/v1/auth/step-up/oidc", "auth.step_up", "rl.public_auth"},
		"completeStepUpOidcReauth": {"POST /api/v1/auth/step-up/oidc/complete", "auth.step_up", "rl.public_auth"},
		// M2-20
		"sendHeartbeat": {"POST /api/v1/agents/me/heartbeat", "agent.heartbeat", "rl.agent_runtime"},
		// M2-44
		"openTerminalSession":   {"POST /api/v1/hosts/{host_id}/terminal/sessions", "terminal.open", "rl.terminal"},
		"listTerminalSessions":  {"GET /api/v1/terminal/sessions", "terminal.read_own", "rl.read"},
		"getTerminalSession":    {"GET /api/v1/terminal/sessions/{session_id}", "terminal.read_own", "rl.read"},
		"attachTerminalSession": {"POST /api/v1/terminal/sessions/{session_id}/attach", "terminal.attach", "rl.terminal"},
		"closeTerminalSession":  {"POST /api/v1/terminal/sessions/{session_id}/close", "terminal.close", "rl.write"},
		// M6-03
		"submitCspReport": {"POST /api/v1/csp-reports", "console.csp_report", "rl.public_auth"},
		// M2-16
		"registerCommand":     {"POST /api/v1/commands", "command.register", "rl.admin"},
		"getCommand":          {"GET /api/v1/commands/{command_id}", "command.read", "rl.read"},
		"updateCommand":       {"PUT /api/v1/commands/{command_id}", "command.register", "rl.admin"},
		"removeCommand":       {"DELETE /api/v1/commands/{command_id}", "command.remove", "rl.admin"},
		"listChannelCommands": {"GET /api/v1/channels/{channel_id}/commands", "command.read", "rl.read"},
		"invokeCommand":       {"POST /api/v1/channels/{channel_id}/commands/{command_id}/invoke", "command.invoke", "rl.trigger"},
		// M2-17
		"autocompleteCommand": {"POST /api/v1/channels/{channel_id}/commands/{command_id}/autocomplete", "command.autocomplete", "rl.trigger"},
		"answerAutocomplete": {"POST /api/v1/command-autocompletions/{request_id}/answer", "command.autocomplete.respond",
			"rl.agent_runtime"},
		// M3-11
		"exportChannel": {"GET /api/v1/channels/{channel_id}/export", "export.channel", "rl.export"},
		// M2-22
		"getThreadCosts": {"GET /api/v1/threads/{thread_id}/costs", "cost.read.thread", "rl.read"},
		"listPrices":     {"GET /api/v1/prices", "price.read", "rl.read"},
		"createPrice":    {"POST /api/v1/prices", "price.manage", "rl.admin"},
		"closePrice":     {"POST /api/v1/prices/{price_id}/close", "price.manage", "rl.admin"},
		// M3-14
		"search":             {"GET /api/v1/search", "search.query", "rl.search"},
		"searchThreadTitles": {"GET /api/v1/search/thread-titles", "search.query", "rl.search"},
		"assistSearch":       {"POST /api/v1/search/assist", "search.assist", "rl.trigger"},
		"answerSearchAssist": {"POST /api/v1/search-assist-requests/{request_id}/answer", "search.assist.respond", "rl.agent_runtime"},
		// M2-13 (AZ-P1: the route names its action and rate-limit class)
		"getRunContext": {"GET /api/v1/runs/{run_id}/context", "run.context.read", "rl.agent_runtime"},
		// M2-28
		"reconcileCosts":           {"POST /api/v1/costs/reconcile", "cost.reconcile", "rl.admin"},
		"submitCostReconciliation": {"POST /api/v1/costs/reconciliations", "cost.reconcile.submit", "rl.admin"},
		"listCostEstimates":        {"GET /api/v1/costs/estimates", "cost.reconcile.read", "rl.read"},
		// M6-05
		"getUsageStats":    {"GET /api/v1/stats/usage", "stats.read", "rl.read"},
		"getRunStats":      {"GET /api/v1/stats/runs", "stats.read", "rl.read"},
		"getToolCallStats": {"GET /api/v1/stats/tool-calls", "stats.read", "rl.read"},
		"getErrorStats":    {"GET /api/v1/stats/errors", "stats.read", "rl.read"},
		"getCostStats":     {"GET /api/v1/stats/costs", "cost.read.aggregate", "rl.read"},
		// M6-15
		"getStatsLive": {"GET /api/v1/stats/live", "stats.read", "rl.read"},
		// M6-14
		"getStatsTimeline": {"GET /api/v1/stats/timeline", "stats.read", "rl.read"},
		"getStatsSlo":      {"GET /api/v1/stats/slo", "stats.read", "rl.read"},
		"getStatsBackends": {"GET /api/v1/stats/backends", "stats.read", "rl.read"},
		// M7-09
		"getStatus":               {"GET /api/v1/status", "status.read", "rl.read"},
		"getPublicStatus":         {"GET /api/v1/status/public", "status.public.read", "rl.public_auth"},
		"createStatusComponent":   {"POST /api/v1/status/components", "status.manage", "rl.admin"},
		"updateStatusComponent":   {"PATCH /api/v1/status/components/{component_id}", "status.manage", "rl.admin"},
		"deleteStatusComponent":   {"DELETE /api/v1/status/components/{component_id}", "status.manage", "rl.admin"},
		"createStatusIncident":    {"POST /api/v1/status/incidents", "status.manage", "rl.admin"},
		"addStatusIncidentUpdate": {"POST /api/v1/status/incidents/{incident_id}/updates", "status.manage", "rl.admin"},
		// M7-06
		"listGdprRequests":   {"GET /api/v1/gdpr-requests", "gdpr.request.read", "rl.read"},
		"createGdprRequest":  {"POST /api/v1/gdpr-requests", "gdpr.request.create", "rl.export"},
		"getGdprRequest":     {"GET /api/v1/gdpr-requests/{request_id}", "gdpr.request.read", "rl.read"},
		"decideGdprRequest":  {"POST /api/v1/gdpr-requests/{request_id}/decide", "gdpr.request.decide", "rl.admin"},
		"downloadGdprExport": {"GET /api/v1/gdpr-requests/{request_id}/export", "gdpr.export.download", "rl.export"},
		// FIX-run-retry-and-orphan-operator
		"retryRun": {"POST /api/v1/runs/{run_id}/retry", "agent.invoke", "rl.trigger"},
		// F-PROJEKT-BEREIT
		"retriggerMessage": {"POST /api/v1/messages/{message_id}/retrigger", "agent.invoke", "rl.trigger"},
		// SERVER-AGENT-TRIGGERERS
		"getAgentTriggerers": {"GET /api/v1/agents/me/triggerers", "agent.triggerers.read", "rl.agent_runtime"},
		// FEAT-delete-spaces-chats
		"deleteSpace":        {"POST /api/v1/spaces/{space_id}/delete", "space.delete", "rl.admin"},
		"restoreSpace":       {"POST /api/v1/spaces/{space_id}/restore", "space.restore", "rl.admin"},
		"getSpaceDeletion":   {"GET /api/v1/spaces/{space_id}/deletion", "space.read", "rl.read"},
		"deleteChannel":      {"POST /api/v1/channels/{channel_id}/delete", "channel.delete", "rl.admin"},
		"restoreChannel":     {"POST /api/v1/channels/{channel_id}/restore", "channel.restore", "rl.admin"},
		"getChannelDeletion": {"GET /api/v1/channels/{channel_id}/deletion", "channel.read", "rl.read"},
		"deleteThread":       {"POST /api/v1/threads/{thread_id}/delete", "thread.delete", "rl.write"},
		"restoreThread":      {"POST /api/v1/threads/{thread_id}/restore", "thread.restore", "rl.write"},
		"getThreadDeletion":  {"GET /api/v1/threads/{thread_id}/deletion", "thread.read", "rl.read"},
		// FEAT-TEAM-CHANNEL-SERVER
		"getChannelTeam":        {"GET /api/v1/channels/{channel_id}/team", "team.read", "rl.read"},
		"enableChannelTeam":     {"PUT /api/v1/channels/{channel_id}/team", "team.update", "rl.write"},
		"disableChannelTeam":    {"DELETE /api/v1/channels/{channel_id}/team", "team.update", "rl.write"},
		"addTeamMember":         {"POST /api/v1/channels/{channel_id}/team/members", "team.update", "rl.write"},
		"removeTeamMember":      {"DELETE /api/v1/channels/{channel_id}/team/members/{member_id}", "team.update", "rl.write"},
		"stopChannelTeam":       {"POST /api/v1/channels/{channel_id}/team/stop", "team.stop", "rl.write"},
		"listComputerDesktops":  {"GET /api/v1/computer/desktops", "computer.desktops.list", "rl.agent_runtime"},
		"openComputerSession":   {"POST /api/v1/computer/sessions", "computer.open", "rl.agent_runtime"},
		"listComputerSessions":  {"GET /api/v1/computer/sessions", "computer.session.read", "rl.read"},
		"stopComputerSession":   {"POST /api/v1/computer/sessions/{session_id}/stop", "computer.stop", "rl.write"},
		"disableComputerDevice": {"POST /api/v1/hosts/{host_id}/computer/disable", "computer.device.disable", "rl.admin"},
	}
	ops := routes.Enabled()
	if len(ops) != len(want) {
		t.Fatalf("Enabled() = %d operations, want %d", len(ops), len(want))
	}
	for _, op := range ops {
		if w := want[op.ID]; w.pattern != op.Pattern || op.Action != w.action || op.RateLimitClass != w.class {
			t.Errorf("operation %+v, want %+v", op, w)
		}
		// Only the exports (M1-50, M3-11), the file downloads (M3-05), the logo (M3-10) and the
		// export package of a privacy request (M7-06) stream a body that is not JSON (route class
		// of downloads).
		if op.Download != (op.ID == "exportAuditEvents" || op.ID == "exportChannel" || op.ID == "downloadFile" ||
			op.ID == "downloadThumbnail" || op.ID == "getBrandingLogo" || op.ID == "downloadGdprExport") {
			t.Errorf("%s: Download = %v", op.ID, op.Download)
		}
		if got, ok := routes.ByPattern(op.Pattern); !ok || got.ID != op.ID {
			t.Errorf("ByPattern(%s) = %+v, %v", op.Pattern, got, ok)
		}
	}
	got, err := routes.Build(stubServer{}, routes.Options{}, routes.SpecCatalog())
	if err != nil || len(got) != len(want) {
		t.Fatalf("Build = %d routes, %v", len(got), err)
	}
	if err := routes.Verify(nil, routes.SpecCatalog()); err == nil {
		t.Error("Verify(nothing) passed although operations are enabled")
	}
	if err := routes.Verify([]string{"GET /api/v1/discovery"}, routes.SpecCatalog()); err == nil {
		t.Error("Verify accepted a pattern of no enabled operation")
	}
	if _, ok := routes.ByID("createDm"); ok {
		t.Error("ByID found an operation that is not enabled")
	}
	if _, ok := routes.ByPattern("GET /api/v1/discovery"); ok {
		t.Error("ByPattern found an operation that is not enabled")
	}
}

// TestOperations_BinaryResponseFlag: the route flag Download marks the operations whose success
// streams bytes (downloadFile, downloadThumbnail; M3-05) or NDJSON lines (exportChannel, M3-11;
// exportAuditEvents, M1-50), so StageRoute gives them
// http.transfer_timeout (02 14.2); getTranscript answers JSON and keeps http.request_timeout.
func TestOperations_BinaryResponseFlag(t *testing.T) {
	for id, want := range map[string]bool{"downloadFile": true, "downloadThumbnail": true, "getTranscript": false, "createFileTicket": false, "getFile": false,
		"exportChannel": true, "exportAuditEvents": true, "downloadGdprExport": true} {
		op, ok := routes.ByID(id)
		if !ok || op.Download != want {
			t.Errorf("%s: found %v, Download %v, want %v", id, ok, op.Download, want)
		}
	}
}

// TestRealTable_PathsBelowBaseURL holds W6 for every enabled operation.
func TestRealTable_PathsBelowBaseURL(t *testing.T) {
	for _, op := range routes.Enabled() {
		if !strings.HasPrefix(op.Path, routes.BaseURL+"/") || !strings.Contains(op.Pattern, " "+routes.BaseURL+"/") {
			t.Errorf("%s: path %q, pattern %q not below %s", op.ID, op.Path, op.Pattern, routes.BaseURL)
		}
	}
}

// TestSpecCatalog_MatchesActionsYAML: the generated catalogue knows every action of
// docs/spec/actions.yaml that a route may carry, with its class, and no system action and no
// action without a class.
func TestSpecCatalog_MatchesActionsYAML(t *testing.T) {
	data, err := os.ReadFile("../../../../docs/spec/actions.yaml")
	if err != nil {
		t.Fatal(err)
	}
	var file struct {
		Actions []struct {
			ID      string `yaml:"id"`
			Right   string `yaml:"right"`
			RLClass string `yaml:"rl_class"`
		} `yaml:"actions"`
	}
	if err := yaml.Unmarshal(data, &file); err != nil {
		t.Fatal(err)
	}
	if len(file.Actions) == 0 {
		t.Fatal("no actions read")
	}
	cat := routes.SpecCatalog()
	for _, a := range file.Actions {
		class, ok := cat.Class(a.ID)
		unreachable := a.Right == "system" || a.RLClass == "none"
		switch {
		case unreachable && ok:
			t.Errorf("action %s (right %q, class %q) is known to the route catalogue", a.ID, a.Right, a.RLClass)
		case !unreachable && (!ok || class != a.RLClass):
			t.Errorf("action %s: catalogue gives %q (known %v), actions.yaml %q", a.ID, class, ok, a.RLClass)
		}
	}
}

func (stubServer) RegisterCommand(context.Context, rest.RegisterCommandRequestObject) (rest.RegisterCommandResponseObject, error) {
	return nil, nil
}

func (stubServer) UpdateCommand(context.Context, rest.UpdateCommandRequestObject) (rest.UpdateCommandResponseObject, error) {
	return nil, nil
}

func (stubServer) RemoveCommand(context.Context, rest.RemoveCommandRequestObject) (rest.RemoveCommandResponseObject, error) {
	return nil, nil
}

func (stubServer) GetCommand(context.Context, rest.GetCommandRequestObject) (rest.GetCommandResponseObject, error) {
	return nil, nil
}

func (stubServer) ListChannelCommands(context.Context, rest.ListChannelCommandsRequestObject) (rest.ListChannelCommandsResponseObject, error) {
	return nil, nil
}

func (stubServer) InvokeCommand(context.Context, rest.InvokeCommandRequestObject) (rest.InvokeCommandResponseObject, error) {
	return nil, nil
}

func (stubServer) AutocompleteCommand(context.Context, rest.AutocompleteCommandRequestObject) (rest.AutocompleteCommandResponseObject, error) {
	return nil, nil
}

func (stubServer) AnswerAutocomplete(context.Context, rest.AnswerAutocompleteRequestObject) (rest.AnswerAutocompleteResponseObject, error) {
	return nil, nil
}

// TestOperations_OwnCredentialFlag (M3-22 design note 12 a): the route flag OwnCredential is set
// exactly for the operations whose only security scheme is pushPreviewToken, which is
// getPushPreview alone.
func TestOperations_OwnCredentialFlag(t *testing.T) {
	var flagged []string
	for _, op := range routes.Enabled() {
		if op.OwnCredential {
			flagged = append(flagged, op.ID)
		}
	}
	if len(flagged) != 1 || flagged[0] != "getPushPreview" {
		t.Fatalf("OwnCredential on %v, want only getPushPreview", flagged)
	}
	if op, ok := routes.ByID("getPushPreview"); !ok || op.Public {
		t.Fatalf("getPushPreview: found %v, public %v", ok, op.Public)
	}
}
