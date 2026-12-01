// SPDX-License-Identifier: Apache-2.0

// Package kit holds the helpers the use case packages of the agents module share (V3-74): the
// resource descriptor of an agent, the caller of a request, the actor of an event, the time and ID
// forms of the API, the wrapping of internal errors and the log keys. It holds no use case and no
// port.
package kit

import (
	"github.com/OWNER/bothy/services/server/internal/kernel/authorize"
	"github.com/OWNER/bothy/services/server/internal/kernel/ids"
)

// AgentResource describes the agent id: kind agent, owned by itself, so agent-self holds for it.
func AgentResource(id ids.ID) authorize.Resource {
	return authorize.Resource{Kind: authorize.ResourceAgent, ID: id, OwnerID: id}
}
