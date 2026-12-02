// SPDX-License-Identifier: Apache-2.0

// Package consumers holds the consumer cursors of the agents module (M2-07): the use cases of
// agents.Consumers and agents.ConsumerAPI over agent_consumer_cursors with fencing, and the move of
// every cursor to the head of a restored log (agents.RestoreCursors, M7-04). The outgoing ports are
// Store and CursorMoveStore (adapters/postgres); the feed of the REST operations is the delivery
// engine of the gateway (agents.ConsumerFeed).
//
// Example:
//
//	svc, err := consumers.New(repo, authorizer, cfg.MaxConsumers)
//	state, err := svc.Take(ctx, "default", holder, head)
package consumers
