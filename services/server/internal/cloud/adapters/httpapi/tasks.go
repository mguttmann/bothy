// SPDX-License-Identifier: Apache-2.0

package httpapi

import (
	"context"

	"github.com/OWNER/bothy/services/server/api/rest"
	"github.com/OWNER/bothy/services/server/internal/cloud"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// AddCloudAccount implements rest.StrictServerInterface (POST /cloud/accounts).
func (h *Cloud) AddCloudAccount(ctx context.Context, req rest.AddCloudAccountRequestObject) (rest.AddCloudAccountResponseObject, error) {
	if req.Body == nil {
		return nil, missingBody()
	}
	t, err := h.overview.StartAccountTask(ctx, cloud.TaskAdd, ids.ID{}, req.Body.Label)
	if err != nil {
		return nil, err
	}
	return rest.AddCloudAccount201JSONResponse{Body: taskREST(t)}, nil
}

// SignInCloudAccount implements rest.StrictServerInterface (POST /cloud/accounts/{account_id}/sign-in).
func (h *Cloud) SignInCloudAccount(ctx context.Context, req rest.SignInCloudAccountRequestObject) (rest.SignInCloudAccountResponseObject, error) {
	t, err := h.overview.StartAccountTask(ctx, cloud.TaskSignIn, ids.ID(req.AccountId), "")
	if err != nil {
		return nil, err
	}
	return rest.SignInCloudAccount201JSONResponse{Body: taskREST(t)}, nil
}

// ActivateCloudAccount implements rest.StrictServerInterface (POST /cloud/accounts/{account_id}/activate).
func (h *Cloud) ActivateCloudAccount(ctx context.Context, req rest.ActivateCloudAccountRequestObject) (rest.ActivateCloudAccountResponseObject, error) {
	t, err := h.overview.StartAccountTask(ctx, cloud.TaskActivate, ids.ID(req.AccountId), "")
	if err != nil {
		return nil, err
	}
	return rest.ActivateCloudAccount201JSONResponse{Body: taskREST(t)}, nil
}

// RemoveCloudAccount implements rest.StrictServerInterface (POST /cloud/accounts/{account_id}/remove).
func (h *Cloud) RemoveCloudAccount(ctx context.Context, req rest.RemoveCloudAccountRequestObject) (rest.RemoveCloudAccountResponseObject, error) {
	t, err := h.overview.StartAccountTask(ctx, cloud.TaskRemove, ids.ID(req.AccountId), "")
	if err != nil {
		return nil, err
	}
	return rest.RemoveCloudAccount201JSONResponse{Body: taskREST(t)}, nil
}

// ListCloudAccountTasks implements rest.StrictServerInterface (GET /cloud/account-tasks).
func (h *Cloud) ListCloudAccountTasks(ctx context.Context, _ rest.ListCloudAccountTasksRequestObject) (rest.ListCloudAccountTasksResponseObject, error) {
	ts, err := h.overview.AccountTasks(ctx)
	if err != nil {
		return nil, err
	}
	return rest.ListCloudAccountTasks200JSONResponse{Body: rest.CloudAccountTaskList{Items: list(ts, taskREST)}}, nil
}

// AnswerCloudAccountTask implements rest.StrictServerInterface (POST /cloud/account-tasks/{account_task_id}/answer).
func (h *Cloud) AnswerCloudAccountTask(ctx context.Context, req rest.AnswerCloudAccountTaskRequestObject) (rest.AnswerCloudAccountTaskResponseObject, error) {
	if req.Body == nil {
		return nil, missingBody()
	}
	t, err := h.overview.AnswerAccountTask(ctx, ids.ID(req.AccountTaskId), req.Body.Answer)
	if err != nil {
		return nil, err
	}
	return rest.AnswerCloudAccountTask200JSONResponse{Body: taskREST(t)}, nil
}

// TakeCloudAccountTaskAnswer implements rest.StrictServerInterface (POST /cloud/account-tasks/{account_task_id}/take-answer).
func (h *Cloud) TakeCloudAccountTaskAnswer(ctx context.Context, req rest.TakeCloudAccountTaskAnswerRequestObject) (rest.TakeCloudAccountTaskAnswerResponseObject, error) {
	code, err := h.reports.TakeAnswer(ctx, ids.ID(req.AccountTaskId))
	if err != nil {
		return nil, err
	}
	return rest.TakeCloudAccountTaskAnswer200JSONResponse{Body: rest.CloudAccountTaskCode{Answer: code}}, nil
}

// ListCloudServices implements rest.StrictServerInterface (GET /cloud/services).
func (h *Cloud) ListCloudServices(ctx context.Context, _ rest.ListCloudServicesRequestObject) (rest.ListCloudServicesResponseObject, error) {
	ss, err := h.overview.Services(ctx)
	if err != nil {
		return nil, err
	}
	return rest.ListCloudServices200JSONResponse{Body: rest.CloudServiceList{Items: list(ss, func(s cloud.ServiceState) rest.CloudServiceState {
		return rest.CloudServiceState{Id: rest.Uuid(s.ID), Version: optional(s.Version), ReportIntervalSeconds: optional(s.ReportInterval),
			ReportedAt: timestamp(s.ReportedAt), Alerts: list(s.Alerts, func(a cloud.Alert) rest.CloudAlert {
				return rest.CloudAlert{Code: a.Code, AccountId: optional(rest.Uuid(a.AccountID)), Since: timestamp(a.Since)}
			})}
	})}}, nil
}

func taskREST(t cloud.AccountTask) rest.CloudAccountTask {
	return rest.CloudAccountTask{Id: rest.Uuid(t.ID), Kind: rest.CloudAccountTaskKind(t.Kind), AccountId: optional(rest.Uuid(t.AccountID)),
		Label: optional(t.Label), State: rest.CloudAccountTaskState(t.State), Code: optional(t.Code), ServiceId: optional(rest.Uuid(t.ServiceID)), Link: optional(t.Link),
		LinkExpiresAt: optionalTime(t.LinkExpiresAt), AnswerReady: t.AnswerReady, CreatedAt: timestamp(t.CreatedAt),
		ExpiresAt: timestamp(t.ExpiresAt), UpdatedAt: timestamp(t.UpdatedAt)}
}

func taskReportOf(t rest.CloudAccountTaskReport) cloud.AccountTaskReport {
	return cloud.AccountTaskReport{ID: ids.ID(t.Id), State: t.State, Code: value(t.Code), Link: value(t.Link),
		LinkExpiresAt: given(t.LinkExpiresAt), AccountID: ids.ID(value(t.AccountId))}
}
