// SPDX-License-Identifier: Apache-2.0

// Package cloud holds the ports of the cloud agents (CA-17, CA-18, docs/spec/28-cloud-agents.md
// sections 16 and 17): the switch cloud or local with its inheritance, the owner's wishes, the
// accounts with their usage history, the cloud sessions, the log and the report of the local
// services. It never holds a token or a login, and nothing of it reaches a person who is not an
// owner of the instance.
package cloud
