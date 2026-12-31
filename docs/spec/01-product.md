# 01 Product

Status: normative, built (M1 to M8). Terms: [00-glossary.md](00-glossary.md). Data: [03-data-model.md](03-data-model.md).
Sync and offline: [04-sync-protocol.md](04-sync-protocol.md). Permissions and actions:
[05-actions.md](05-actions.md), [07-permissions.md](07-permissions.md). Agents: [09-agents.md](09-agents.md),
[10-backend-policy.md](10-backend-policy.md). Push: [13-push-notifications.md](13-push-notifications.md).
Apps, technical: [15-client-architecture.md](15-client-architecture.md). Terminal:
[24-terminal.md](24-terminal.md). Visualization: [25-visualization.md](25-visualization.md).
Design: [docs/design/](../design/README.md).

This chapter describes what people see and operate. It does not define permissions; every
operation names the action from the action catalogue that the server checks. The app shows only
what the server allows and contains no permission logic of its own.

## 1. Vision

Bothy is a **command center for AI agents in chat form**: chat, live view, grants,
terminal, costs and statistics in one self-hosted, open-source app. Agents are Hermes
Agent, Claude Code and others that connect through the public API.

1. **Chat like Discord.** Structure and operation like Discord; AI agents are full participants.
2. **Live view.** Every thread is an agent session: you see the agent working
   (live box with tool and status lines), answer its questions and approve actions with a
   button.
3. **Grants.** Every person sees and controls only what has been granted to them; the server
   checks this on every access ([07-permissions.md](07-permissions.md)).
4. **Terminal.** A real shell or an interactive Claude Code session on a connected
   host, in the desktop app, on the phone and in the web console. Security is built in and cannot
   be turned off: a separate permission per host, confirmation on every opening, an end-to-end
   encrypted stream, audit, idle timeout ([24-terminal.md](24-terminal.md)).
5. **Costs.** Every agent shows what it runs on (personal subscription or organization key),
   and in organization mode what a run, a thread, a space costs
   ([10-backend-policy.md](10-backend-policy.md)).
6. **Statistics.** Own, native visualizations in apps and console: live topology of the runs,
   backend view, delivery live, executive page, playable timeline, TV mode; for
   operations the same views as a Grafana panel plugin ([25-visualization.md](25-visualization.md)).
7. **Own instance.** An instance belongs to one organization and runs on its own hardware or in
   its own cloud. Hermes Agent is one agent framework among several, not the core.
8. **Showcase standard.** What people see (apps, console, Grafana plugin, README, docs site,
   release pages) should be clear to a person within one minute at first sight. Images and video
   come from a demo instance with invented data (PLAN, milestone M7).

## 2. Personas

Described neutrally; the names are examples. Roles are templates for grants, not a separate
kind of permission (Baseline section 3).

| Persona | Goal | Typical tasks | Devices | Grants (example) |
|---|---|---|---|---|
| **Owner** (Alex) | Work with agents and lead the instance in terms of content | Chats with agents in all spaces, give grants, configure agents and backend policy, keep an eye on costs, read the audit; on the go, open a terminal on their own host from the iPhone, or tell an agent to do a task on their Mac or Windows computer (3.9); live topology and executive page | Desktop (Mac or Windows), iPhone | Owner: everything except other people's direct messages; terminal on every host, unless I6 blocks it ([24-terminal.md](24-terminal.md), section 7) |
| **Deputy** (Sam) | Operate granted spaces day to day | Trigger agents in the Support space, answer questions, review drafts; approve actions only if the capability has been given | iPhone, Android, laptop | `trigger` on the Support space, plus `upload`; no `approve_actions`; no terminal |
| **Developer** (Robin) | Work on code with a runner agent | Posts in dev forums, read tool output, stop runs, watch costs and context, resume sessions; in the terminal on her own host, use `claude` interactively | Desktop with keyboard | `trigger` on a dev forum with project binding; grant `terminal` only on the host assigned to her (SR10); for isolation see [21-dev-isolation.md](21-dev-isolation.md) |
| **Instance operator** | Install the instance and keep it running | Compose installation, login providers, backup, updates, status page, monitoring; pair hosts and declare the LLM login; Grafana with the panel plugin; TV mode in the office | Web console, command line, Grafana | Owner or a separate person with the owner role; not to be confused with the operator agent (`operator`) |
| **Bot developer** | Connect an agent or an app | Build an adapter or app with the SDK, write the manifest, request a token from the owner, test webhooks | Own environment, web console of the owner | App or agent principal with scopes; at most `write` (R-DM-08) |

## 3. Feature list

Column "Milestone": **core** = content of a build milestone (the plan defines the order), **later** =
wanted, but after the core milestones, **never** = deliberately excluded, with a reason. Column
"Where": D = desktop (macOS, Windows), M = mobile (iOS, Android), W = web console, API = the
public API alone: the server has the function and no app offers it yet. A row of an app names
only what that app can do, and a row of the place API names its operations; a test holds both
against the sources of all apps together, not per app
(`tools/docs/tests/test_feature_list_callers.py`), and the ticket that builds a view moves its
row to the app ([PLAN](../PLAN.md) V3-18). Where a feature of the addendum of 2026-10-10 is
built in several milestones, the remark names the build milestones from the
[plan](../PLAN.md).

### 3.1 Structure and conversations

| Feature | Milestone | Where | Action(s) | Remark |
|---|---|---|---|---|
| Spaces collapsible per device, personal order across devices | core | D, M | `sidebar.update` | global order only through administration (`space.reorder`) |
| Text channels with main thread and threads from messages | core | D, M | `thread.create`, `message.create` | |
| Forum channels with a dense post list, tags, Done section | core | D, M | `thread.create` | list instead of cards (study B); on desktop in the forum overview D15, pinnable as a column (R-PR-17); the tags of a post are chosen when it is created and shown and filtered in the list |
| Change the tags of a post; create, rename, order and delete the tags of a forum | core | API | `thread.tags.set` (`setThreadTags`), `forum_tag.manage` (`createForumTag`, `updateForumTag`, `moveForumTag`, `deleteForumTag`) | no app offers it yet: the tags of a forum come from an import or the API, and a post keeps the tags of its creation (V3-18) |
| Open posts and threads nested under their channel in the sidebar | core | D, M | `thread.read` | as in Discord; selection, order and markers in 6.8 (addendum of 2026-10-27) |
| Dev forum with project binding and runner agent | core | D, M | `channel.project.bind` | triggering only with `project_bindings.ready` |
| Button "New post" or "New chat" | core | D, M | `thread.create` | replaces the detour through a helper channel; also as "+" at the forum row in the sidebar, without a dialog (6.8) |
| Fixed thread ID, auto title with source, edit title | core | D, M | `thread.title.update` | a manual title is never overwritten automatically |
| Set Done, a new message reopens | core | D, M | `thread.close`, `thread.reopen` | section 6.1 |
| Move a thread (only channels with the same operator) | core | D | `thread.move` | the dialog shows only valid targets |
| Create a space; create a plain text channel in a space | core | D, M | `space.create` (`createSpace`), `channel.create` (`createChannel`) | section 6.25; renaming a space or a channel and the topic of a channel stay API operations |
| Delete a space, channel, project or chat, with undo; optionally the project folder to the trash | core | D, M | `space.delete`, `channel.delete`, `thread.delete` and their restores | section 6.18; not in the web console (addendum of 2026-11-01) |
| Direct messages between people | later | D, M | `dm.create` | switch `dm.enabled`; without an agent |
| Threads in threads | never | | | one level is enough; deeper trees fragment agent sessions |
| Voice and video channels, screen sharing | never | | | not core to the product; large operational effort (Baseline 4) |
| Multiple servers, server bar, public invite links | never | | | one instance is one organization (B13); outsiders join only when the owner creates them |
| Role hierarchy like Discord | never | | | grants with levels and capabilities replace roles (ADR 0018) |

### 3.2 Agents

| Feature | Milestone | Where | Action(s) | Remark |
|---|---|---|---|---|
| Operator per channel visible in the channel header | core | D, M | `channel.read` | without an operator it says "No agent answers here" |
| Default operator of a space; behavior of a channel (prompt, skills, mention rules, `auto_thread`) | core | API | `space.operator.set` (`setSpaceOperator`), `channel.behavior.update` (`putChannelBehavior`) | no app offers it yet (V3-18). The operator of one channel is set in the apps only inside a flow: "New project" with its banner "Project not ready" (6.9), "Add forums for existing folders" (6.10), "New agent" (6.20) and the switch of an imported channel ([22](22-import-migration.md) 13.3); no view sets it for any other channel |
| Live box running, pinned, with stop | core | D, M | `run.read`, `run.cancel` | section 6.2 |
| Live box collapsed after the end, expandable | core | D, M | `run.read` | |
| Retry a failed or cancelled run on its line | core | D, M | `agent.invoke` (`retryRun`) | section 6.2, addendum of 2026-10-30 |
| Trigger state as icons on the message | core | D, M | | replaces status emoji (section 6.3) |
| Follow-ups during a run | core | D, M | `run.followup.create` | |
| Buttons, selects, forms on messages | core | D, M | `interaction.create` | once, only for those authorized |
| Slash commands with suggestions and options | core | D, M | `command.invoke`, `command.autocomplete` | control commands (`/stop`) never go to the model |
| One agent session per thread, earlier sessions, start over, resume | core | D, M | `agent_session.reset`, `agent_session.bind` | the apps resume an earlier session of the same thread; an external reference and a takeover from another thread stay with the API ([09-agents.md](09-agents.md) 9.4) |
| Backend policy badge in the session column, the live box and on the agent card | core | D, M, W | `agent.read` | Personal or Organization; the thread header shows no badge (AUD-PKG-P01/11) |
| Costs per run and thread (organization: estimate until reconciliation) | core | D, M | `cost.read.thread` | with Personal only information |
| Overview "Running now" | core | D, M | `run.overview.read` | as live cards or list (D10, M11; addendum of 2026-10-24) |
| Run history: finished runs with tokens, duration, cost and their steps | core | D, M, W | `run.overview.read`, `run.read` | tab of D12, M10 and the console live view ([25-visualization.md](25-visualization.md) 6.7; addendum of 2026-11-04) |
| Run graph: agent, subagents, workflows and background jobs as a tree on a time axis, live | core | D, M | `run.read` | D14, M12; addendum of 2026-10-24; not in the web console (no chat, ADR 0028) |
| Typing indicator (people); the agent "types" through the live box | core | D, M | `typing.start` | |
| Presence of agents (online, degraded, offline) | core | D, M | `agent.read` | people have no presence |
| Presence of people ("online") | never | | | reveals working hours; privacy and co-determination (study C, R5) |
| Create a built-in agent from a template, an interview or a form, with a preview of everything it gets | core | D, M, W | `agent.create`, `agent.update`, `agent.interview`, `agent.templates.read` | section 6.20; stage A1 ([26-builtin-agents.md](26-builtin-agents.md)), only with a runner that hosts agents |
| Edit, re-host and disable a built-in agent; undo a definition change | core | D, M, W | `agent.update`, `agent.definition.read`, `agent.host.set`, `agent.disable` | section 6.20; stage A1 |

### 3.3 Messages

| Feature | Milestone | Where | Action(s) | Remark |
|---|---|---|---|---|
| Markdown, code blocks, long answers without splitting, collapsed with "Show more" | core | D, M | `message.create` | limit `message.max_content_bytes`; a single code or quote block copies on its own (6.12); a longer text goes as one attachment of the same message and a long paste becomes a file (6.13, addendum of 2026-10-29) |
| Edit and delete own messages, view versions | core | D, M | `message.update`, `message.delete`, `message.revisions.read` | no editing deadline |
| Reply with quote | core | D, M | `message.create` | |
| Reactions with a free Unicode character | core | D, M | `reaction.add` | status is not a reaction |
| Mentions of people and agents | core | D, M | `message.create` | suggestions only from what is visible |
| @everyone, @here, role mention | never | | | noise; notification per channel is enough |
| Pin (moderation) | core | D, M | `pin.create` | needs `manage` |
| Templates: insert a personal template or one of the channel, save a text as a personal template | core | D, M | `template.read`, `template.manage` (`createPersonalTemplate`) | |
| Create a template of a channel; change and delete a template | core | API | `template.manage` (`createChannelTemplate`, `updateTemplate`, `deleteTemplate`) | no app offers it yet: a saved template cannot be changed or deleted in an app (V3-18) |
| Drafts across devices | core | D, M | `draft.write` | notice when a newer, different draft of another device was overwritten (04 14) |
| Read receipts of other people | never | | | performance monitoring; the read state stays personal (ruling R-PR-03) |
| Polls, widgets, to-do lists in text | never | | | agents deliver forms through components |
| Stickers, GIF search, profile decorations, banners | never | | | distraction, license questions (Baseline 4) |
| Link preview from the server | never | | | the server loads no foreign URLs (SSRF) |
| Link preview in the client | later | D, M | | only after opt-in per person, because the app then contacts foreign servers |

### 3.4 Files and voice

| Feature | Milestone | Where | Action(s) | Remark |
|---|---|---|---|---|
| Files and images with preview, in and out | core | D, M | `file.upload`, `file.read` | served only after the scan |
| iPhone: photo, camera, file | core | M | `file.upload` | |
| Record a voice message, play it, transcript | core | D, M | `file.upload`, `file.transcribe` | switch `voice.enabled`; AAC (15-client-architecture.md) |
| Share from other apps into a chosen target | core | M, macOS | `message.create`, `file.upload` | Windows see the next row |
| Share from other apps on Windows | later | D | | needs MSIX identity; after the first Windows release |
| Export of a channel | core | D | `export.channel` | capability `export`, step-up; in the channel menu of the desktop app, not in the web console; the file holds the messages and the metadata of their attachments, not the files themselves (D-M3-11-2) |
| Picture of a person (avatar): set, remove | core | API | `self.profile.update` (`setMyAvatar`, `deleteMyAvatar`) | no app sets or shows the picture (the sync engine stores `avatar_file_id`, no view reads it) (V3-29); agents have no operation for a picture ([12-files.md](12-files.md) 3.7) |

### 3.5 Notification, search, navigation

| Feature | Milestone | Where | Action(s) | Remark |
|---|---|---|---|---|
| Unread counter, mention counter | core | D, M | | from `read_states` and `mentions` |
| View "Mentions" | core | D, M | `mention.list` | |
| Notification per space, channel, thread (all, mentions, mute), quiet hours | core | D, M | `notification_pref.update`, `quiet_hours.update` | section 10 |
| Push without content; the app fetches the text | core | M, macOS | `push.register` | Windows: notification area with its own connection |
| Push through the Windows service (WNS) | later | D | | without a running app no notification; Baseline R-Push |
| Email notifications | never | | | content does not belong in mailboxes (Baseline 4) |
| Full-text search with permission filter | core | D, M | `search.query` | hits only from what is visible |
| Quick switcher Cmd/Ctrl+K | core | D | | on mobile as a search field at the top |
| Keyboard shortcuts | core | D | | section 7 |
| Multiple windows, thread as its own window | later | D | | multi-window in Flutter still experimental (15-client-architecture.md) |
| iPad layout with columns | later | M | | until then the scaled iPhone layout |

### 3.6 Offline, sync, devices

| Feature | Milestone | Where | Action(s) | Remark |
|---|---|---|---|---|
| Read offline (recently opened threads) | core | D, M | | cache according to [04](04-sync-protocol.md) section 13 |
| Send offline with a queue, states visible | core | D, M | | section 6.6 |
| Read state, drafts, settings, sidebar in sync | core | D, M | | |
| Approve, revoke a device; end sessions | core | D, M, W | `device.approve`, `device.revoke`, `session.revoke` | new devices wait |
| Own sign-in methods: password with one-time code, passkeys, linked login services | core | D, M, W | `identity.read`, `local_credential.set`, `passkey.register`, `identity.link` | Settings, Sign-in (D8) and the console page "Sign-in" (5.5); a passkey where the platform can create one (the console, the Windows app over Windows Hello, a phone build with a public domain); revoking an own passkey and unlinking an identity have no view and stay with the API ([08-identity.md](08-identity.md) 2.5, 3.3) |
| Export of the own data: request, state, archive | core | D, M | `gdpr.request.create`, `gdpr.request.read`, `gdpr.export.download` | step-up; Settings, Privacy (D8); the archive is saved on the desktop and the phone; a deletion or rectification request and the decision of an owner have no view and stay with the API ([20-privacy.md](20-privacy.md) 5.1) |
| End-to-end encryption of chat content | never | | | agents must read (Baseline 4); the terminal stream, by contrast, is end-to-end encrypted (3.8) |
| Chat in the browser | never | | | web only for the console (ADR 0028) |

### 3.7 Administration, operations, integration

| Feature | Milestone | Where | Action(s) | Remark |
|---|---|---|---|---|
| Create, disable people; groups | core | D, W | `user.create`, `user.disable`, `group.*` | no self-registration |
| Grant wizard with plain-language preview and I1 check | core | D, W | `grant.create` | step-up |
| "Who has access?" with origin | core | D, W | `access.explain` | |
| "View as person" (read only) | core | D, W | `access.view_as` | logged |
| Agents: backend switch, costs, tokens, commands | core | D, W | `agent.billing_mode.set`, `cost.read.aggregate`, `token.create` | |
| Reconcile the costs of runs by hand (amounts per run from an invoice) | core | API | `cost.reconcile` (`reconcileCosts`) | no app offers it yet: the button [Reconcile] of A5 is not built, the reconciler app or the API sets the amounts (V3-60) |
| Agents of an adapter: create, tool class, features, disable and enable | core | D, W | `agent.create`, `agent.tool_class.set`, `agent.update`, `agent.disable`, `agent.enable` | section 5.2 A5; a built-in agent is created and edited as in 6.20 |
| Filter the audit, verify the chain | core | D, W | `audit.read`, `audit.verify` | |
| Statistics | core | D, W | `stats.read` | |
| Live topology of the agent runs, backend view, delivery and sync live, playable daily timeline | core | D, M, W | `stats.read`, `cost.read.aggregate` | own measurement, no values per person; [25-visualization.md](25-visualization.md); mobile screen M10; build: visualization track after the early M4 tickets against fixtures, server and apps M6 |
| Executive page with SLO traffic light "own measurement" | core | D, M, W | `stats.read`, `cost.read.aggregate` | traffic light only for owners; build M6 |
| Cloud agents: what needs the owner, sessions, accounts with their usage, the switch cloud or local, limits and log | core | D, M | `cloud.settings.read`, `cloud.settings.set`, `cloud.account.read`, `cloud.account.pause`, `cloud.session.read`, `cloud.log.read`, `cloud.place.read`, `cloud.place.set` | owners only; [28-cloud-agents.md](28-cloud-agents.md) 21; screens D16 and M14 |
| TV mode (full screen, dark, rotating views) | core | D, W | `stats.read` | costs hidden by default; build M6; screen D13 |
| Grafana panel plugin "Bothy Live" for operations | core | Grafana | none (permissions of Grafana) | build M7; unsigned locally until V1, signature later |
| Embed Grafana dashboards in apps | never | | | only optionally in the web console, off by default ([ADR 0069](../adr/0069-visualization-on-two-levels-without-iframes-in-apps.md)) |
| Status page | core | D, M, W | `status.read` | public only with `status.public_enabled` |
| Import from Discord | core | W | `import.manage` | [22-import-migration.md](22-import-migration.md) |
| Install apps, webhooks | core | W | `app.install`, `webhook_out.manage`, `webhook_in.create` | |
| Emergency actions on the phone: revoke a device, revoke a grant, disable a person, stop a run | core | M | `device.revoke`, `grant.revoke`, `user.disable`, `run.cancel` | large flows (create a grant, audit, statistics) only on desktop and web |
| Marketplace for bots | never | | | the owner installs apps deliberately; no catalogue of third-party providers |

### 3.8 Terminal

Normative: [24-terminal.md](24-terminal.md). Build: server and host service M2, desktop M4, mobile M5,
web console M6.

| Feature | Milestone | Where | Action(s) | Remark |
|---|---|---|---|---|
| Open a terminal: login shell on a connected host (macOS, Linux, Windows) | core | D, M, W | `terminal.open` | fresh step-up per opening, in the console passkey only ([ADR 0070](../adr/0070-terminal-in-the-web-console.md)); screens D11, M8 |
| Claude Code session in the terminal (profile `claude`) | core | D, M, W | `terminal.open` | interactive `claude` in a work folder from the allow list of the person's own session user (ruling T13), separate from the runner; only on hosts with a declared LLM login (I6) |
| Session list per host, detach and reattach, also from another device | core | D, M, W | `terminal.read_own`, `terminal.attach` | the session keeps running for `terminal.detach_grace`; another device with a new step-up |
| End a session | core | D, M, W | `terminal.close` | owners end any session |
| Extra keys bar (Esc, Tab, Ctrl, Alt, arrows, `\|`, `~`, `/`, `-`) and hardware keyboard | core | M | | build M5; screen M8 |
| Host fingerprint and key pinning per device with a hard warning on a change | core | D, M, W | | [24-terminal.md](24-terminal.md), section 5.5 |
| Create a host, pair it, confirm the fingerprint, declare the LLM login, assign a session user per person, disable, retire | core | D, W | `host.read`, `host.manage` | owner only, step-up, audit; without an own session user no terminal (SR12); screen A8 |
| Grant `terminal` per host | core | D, W | `grant.create` | owner only; for non-owners it takes effect only on the host assigned to them (SR10); the preview says so |
| Take over a runner's thread in the terminal | later | D | | only when runner and host service run as the same user in a dev environment ([24-terminal.md](24-terminal.md), section 11.3) |
| File transfer and clipboard through the terminal channel | later | D, M, W | | blocked in this version (OSC 52, [24-terminal.md](24-terminal.md), section 11.2) |
| Recording of terminal content | never | | | metadata only; whether evidence obligations require a recording is an owner question (default: no) |
| Terminal for agents or apps | never | | | an agent never opens a terminal session; an agent that prompt injection controls must not reach a host through it (T-TM-09). Operating a desktop of the owner is computer use (3.9), not a terminal session |

### 3.9 Computer use

Normative: [27-computer-use.md](27-computer-use.md) (owner ruling OR-1 of 2026-11-26,
[ADR 0079](../adr/0079-agent-computer-use-on-a-paired-desktop.md)). Stage CU: helpers and host
service CU-02 and CU-03, server CU-04, MCP server CU-05, runner CU-06, clients CU-07.

| Feature | Milestone | Where | Action(s) | Remark |
|---|---|---|---|---|
| An agent operates a desktop of the owner (macOS, Windows) completely: any app, the terminal, the browser, the system settings | core | | `computer.desktops.list`, `computer.open`, `computer.attach` | stage CU; only in a run the owner started with an own message, only on a desktop the owner enabled on that machine (SR13); no app tiers, no confirmation per session or action |
| Order work on a named desktop from any client, the phone included | core | D, M | | the owner's message in the thread is the order; the agent opens the session |
| Enable a desktop: operating system permissions and the helper's switch "Allow computer control" | core | | | only at the machine (the switch, or `bothy-host computer enable --account <name>` with administrator rights for a machine nobody sits at); off after installation |
| Switch the enablement of a desktop off | core | D, M, W | `computer.device.disable` (`disableComputerDevice`) | from any client of the owner (CU-07); switching on again only at the machine |
| Status chip while an agent controls, with stop; tray entry on the desktop | core | D, M | `computer.session.read` (`listComputerSessions`), `computer.stop` (`stopComputerSession`) | the apps show it (CU-07); metadata only (desktop, frontmost app, action count, locked); never a screenshot |
| Stop with Esc or the indicator at the machine; pause while the screen is locked | core | | | the helper; the agent reports a locked machine in the thread |
| Screenshots in the thread | later | | | F3 of the design note; not in stage CU |
| Live view of what the agent sees | later | D, M | | CU-10; owner only, unstored |
| Computer use for persons other than the owner | later | | | CU-12; needs its own ADR and a codetermination assessment |

## 4. Information architecture

```text
Instance (branding, status page)
+-- Spaces (sidebar, collapsible, category color, icon, default operator)
|   +-- Text channel -> Main thread -> threads from messages (open ones nested in the sidebar)
|   +-- Forum        -> Post list   -> one thread per post (tags, Done section; open posts
|                       (forum overview)   nested in the sidebar; with a project binding every
|                                          post is one agent session)
+-- Direct messages (later)
+-- Cross-cutting: Running now, Mentions, Search, Quick switcher, Settings
+-- Hosts (terminal): profiles and own sessions per host
+-- Live and statistics: live topology, executive page, timeline, TV mode
+-- Administration (desktop and web console; emergency actions on mobile)
Before login: server address, login, enrollment code, device waiting, pairing (5.6)
```

A thread is the same object with a fixed ID everywhere: in a forum a post, in a text channel a
thread from a message. Its agent session, runs and costs are attached to it.

The two channel kinds differ in what one conversation is. A **text channel** (`#`) is one shared
conversation (the main thread); side conversations are threads started from its messages. In a
**forum** every post is its own conversation with its own title, tags and Done state; in a forum
with a project binding (dev forum, icon `channel.project`) every post is one agent session in the
project, so a project has as many parallel chats as it has open posts. The app says this in the
tooltip of the channel icon, as the subtitle of the channel header and in the empty state of a
forum (addendum of 2026-10-27, D-SB-10).

Every forum whose operator is the Claude Code runner is a Claude Code chat (addendum of
2026-10-30, R-PR-27, [09-agents.md](09-agents.md) 18.1). The project folder need not be a Git
repository: the runner reports a bound folder without Git as ready. A forum without a project
binding works in the runner's default folder (`runner.default_workspace`) when its operator set
one; without it, a message there fails with a sentence that says the forum has no project folder
and to bind one. Every failed run shows its cause in the thread next to the reason, never only
"Error in the adapter".

## 5. Screens

Symbols in the wireframes: `v`/`>` expanded/collapsed, `#` text channel, `=` forum, `{}` forum
with a project binding, `'-` thread row nested under its channel, `[+]` new chat or new post, `*`
unread or run active, `(3)` counter, `[ ]` button or field, `[A]` agent (rounded square),
`(AL)` person (round), `(o)` running, `[!]` waiting for you, `(@)` mention, `(z)` queue,
`(v)` done, `(x)` failed, `(-)` cancelled. Trigger state on messages in
curly braces: `{ok}` done, `{..}` in progress, `{z}` queue, `{x}` failed,
`{->}` follow-up delivered. Rendered design: [design system](../design/README.md) with the
images from `docs/design/previews/`.

### 5.1 Desktop (macOS, Windows)

**D1 Main view, forum.** Three columns: spaces and channels with their open threads (brand
surface), history with a pinned live box, right session column (collapsible, instead of a member
list). No server bar on the left (B13). Under each forum its open posts and under each text channel
its open threads appear as nested rows with a tree line, as in Discord; in a forum with a project
binding every post is one agent session, so the sessions of a project are visible and open with one
click. Which rows show, their order, markers and the "+" action are in 6.8. A click on the forum
name opens the forum overview D15 in the content column; pinned (Cmd+Shift+O, button "Pin" in the
overview), the overview is its own column between sidebar and history, and D1 has four columns.
Every column border can be dragged: between sidebar, pinned overview, history and session column,
and between the main history of a text channel and a thread open beside it (D2); widths are
stored as the setting `layout.column_widths` (names `sidebar`, `post_list`, `main_history`,
`session`; the history, or the thread beside a main history, takes the rest). No column becomes
narrower than `DsLayout.columnMin` by a drag; a stored width wider than the window shrinks to fit.
A border also moves without a pointer (section 8, addendum of 2026-11-12): Tab reaches it, Arrow
left and Arrow right move it while it has the keyboard focus, and for a screen reader it is a
slider whose "increase" and "decrease" make its column wider and narrower.
Below `ui.desktop_min_width_four_columns` the session column collapses, below
`ui.desktop_min_width_three_columns` a pinned overview column returns to the content column
(navigation stack as on the phone). Addendum of 2026-10-27 (R-PR-17, replaces the four fixed
columns of R-PR-01).

When a thread or a forum post is open next to its channel column (the main history of a text
channel, D2, or the pinned overview of a forum), the button "Hide channel" in the thread header
and Cmd+Shift+H (Ctrl+Shift+H) hide that column, so the thread takes the whole content width;
"Show channel" and the same keys show it again. The choice is kept on this device like the pin
of the overview, never synchronized, and stays while the person opens other threads, from the
sidebar or elsewhere; the pin itself does not change. The main history of a channel alone has
nothing to hide. Addendum of 2026-10-28 (R-PR-19).

The right session column is collapsible the same way: the button "Hide session" in the header of
a thread or main history and Cmd+Shift+I (Ctrl+Shift+I) hide it, so the history takes its width;
"Show session", the same keys, "Pin" and a slim rail with a "Show session" button at the right
edge of the window show it again. The rail is there only while the column is hidden and the
window is wide enough for it. The choice is kept on this device like the channel column, never
synchronized, and stays while other threads open; it is kept apart for the two layouts (shown by
default beside a forum post or a main history alone, collapsed by default beside a thread of a
text channel, D2). Addendum of 2026-10-29 (R-PR-22).

```text
+----------------------------------+---------------------------------------+------------------------+
| [^] Bothy                        | Gateway: resume after network change  | Session            [x] |
| [Jump to ...  Cmd+K]             | {} server  [Organization]  1,84 USD   |                        |
| (o) Running now           (2)    | estimate  [Done] [Pin] [Hide session] | [A] dev-runner         |
|                                  | +- (o) Running 4:12  62 % 0,62 USD -+ |     online             |
| v [H] Support                    | | Checking if resume restores ...   | | Backend [Organization] |
|     # general                    | | [ok Read] internal/sync/gw.go     | | Model      model-large |
|       '- Export format       (1) | | [.. Bash] go test ./internal/...  | | Session   0193f2a7-..  |
|     = requests          * (3)    | | > On resume, the focus is taken.. | | Project   server, main |
|     # alerts  (muted)            | | [Stop]  Messages = follow-up      | |                        |
| v [<>] Engineering               | +-----------------------------------+ | Context  [######----]  |
|     {} server  [+]          *    | [A] dev-runner AGENT 10:14            | Thread cost   1,84 USD |
|       '- New chat (draft)        |   Cause: ... [code block]             |         (estimate)     |
|      >'- (o) Gateway: resume a.. |   [v Ran 12 min, 3 tools  >]          | Runs                5  |
|       '- [!] Check migration 0.. | [A] dev-runner AGENT 10:16            |                        |
|       '- (@) Review: grant.. (1) |   Approval needed: go test ...        | Earlier sessions (2)   |
|       '- Search: hits in tran..  |   [Allow once][Session][Always]       | Pinned (2)             |
|       '- All posts           (1) | |(SA) Sam: @Alex can you ...     (!)  | Files (3)              |
|   > {} apps                 *    | (AL) Alex 10:22 {..} @dev-runner ...  |                        |
|     # releases                   | ... Sam is typing                     |                        |
| > [M] Marketing             *    |                                       |                        |
| > [R] Research                   |                                       |                        |
|                                  |                                       |                        |
| (AL) Alex         [Settings]     | [+] Follow-up to dev-runner [Mic][>]  |                        |
+----------------------------------+---------------------------------------+------------------------+
```

**D2 Text channel with an open thread.** No post list. A thread opens to the right of the
main thread; the session column is then collapsed until the person shows it ("Show session",
Cmd+Shift+I or the rail, D1), and that choice is kept on this device. The border between the
two can be dragged (`main_history`; without a stored width they share the room), and "Hide
channel" or Cmd+Shift+H leaves the thread alone in the content column (D1, R-PR-19). The header names the
operator. The open threads of the channel are nested under it in the sidebar (6.8); the selected
one is marked there.

```text
+--------------------------+------------------------------------------------+------------------------------------------+
| v [H] Support            | # general   Operator: support-agent    [Topic] | #general > Request summary               |
|     # general            |                                                | [Organization]  [Done]  [...]            |
|       '- Export format   | (SA) Sam 09:12                                 |                                          |
|      >'- Request summ..  |   Customer asks about the export format.       | [v] Ran 2 min, 1 tool, 0,04 USD >        |
|     = requests    * (3)  |   [Thread: Export format, 4 replies >]         | [A] support-agent AGENT 09:31            |
|     # alerts             | (AL) Alex 09:30 {ok}                           |   The request concerns ... (truncated)   |
|                          |   @support-agent summarize the request         |   [Show more]                            |
|                          |   [Thread: Request summary 4711 >]             | (AL) Alex 09:33 {->}                     |
|                          | (RO) Robin 09:41                               |   Please also name the deadline.         |
|                          |   Thanks, I'll take it from here.              |                                          |
|                          |                                                |                                          |
|                          | [+] Message to #general              [Mic][>]  | [+] Follow-up to support-agent [Mic][>]  |
+--------------------------+------------------------------------------------+------------------------------------------+
```

**D3 Thread view: live box in four states.** Running (pinned), collapsed after the end, waiting
for an answer, failed. Specification: [components.md](../design/components.md) section 2. The
expanded box has a button "Graph" that opens the run graph D14 (addendum of 2026-10-24).

```text
+--------------------------------------------------------------------------------+
| (o) Running 4:12   Context 62 %   48,1k tokens   0,62 USD   [Organization] [v] |
| Checking if resume restores the focus after the network change.                |
|   [ok Read ] internal/sync/gateway.go                              0,4 s       |
|   [ok Grep ] resume_window                                          0,2 s      |
|   [.. Subagent] Write test cases for 4006                                      |
|       [.. Bash] go test ./internal/sync/...                     running 38 s   |
|   2 earlier steps [show]                                                       |
| > On resume, the focus is taken over from the gateway session; it is still     |
| > open whether expired threads are dropped silently.                           |
| [Stop]   New messages in this thread go to the run as a follow-up.             |
+--------------------------------------------------------------------------------+
```

```text
+--------------------------------------------------------------------------------+
| (v) Ran 28 min   3 tools   2 subagents   1,20 USD estimate                [>]  |
+--------------------------------------------------------------------------------+
```

```text
+--------------------------------------------------------------------------------+
| [!] Waiting for you  2:03  0,18 USD                                [Personal]  |
| Which database should the test use?                                            |
|   Database [Local container  v]   Port [55432   ]   [Answer]                   |
+--------------------------------------------------------------------------------+
```

```text
+--------------------------------------------------------------------------------+
| (x) Failed   Backend mismatch: reported organization, configured personal      |
| [Try again]  [Details]                                                         |
+--------------------------------------------------------------------------------+
```

**D4 Components on messages.** Approval buttons (once, session, always, deny), selection,
form; after use, a line with the person and the choice.

```text
+--------------------------------------------------------------------------------+
| [A] dev-runner AGENT 10:16                                                     |
|   +- [Shield] Approval needed ------------------------------------------+      |
|   | go test wants to use the network for the test database.              |     |
|   | [Allow once] [For this session] [Always] [Deny]                      |     |
|   | [Lock] Only Alex or an owner can approve this.                       |     |
|   +---------------------------------------------------------------------+      |
|   +- Choose model ------------------+   +- Question ---------------------+     |
|   | [model-large            v]      |   | Customer    [Text          ]   |     |
|   |  > model-large                  |   | Priority    [normal v]         |     |
|   |    model-fast                   |   | [Submit]                       |     |
|   +---------------------------------+   +--------------------------------+     |
|   After use:  {ok} Alex chose 'Allow once', 10:24                              |
+--------------------------------------------------------------------------------+
```

**D5 Slash autocomplete.** Opens on "/" at the start of a line. Commands of the operator first,
commands of the same name from other agents with their handle. Options with suggestions from the
agent.

```text
+--------------------------------------------------------------------------------+
| +- Commands from dev-runner (operator of this channel) -------------------+    |
| | > /status   State of the current run                    control command |    |
| |   /stop     Cancel the run, never goes to the model     control command |    |
| |   /model    Choose a model for this session             name            |    |
| |   /stats    Channel metrics                             research-bot    |    |
| +-------------------------------------------------------------------------+    |
| [+] /st|                                                          [Mic][>]     |
|                                                                                |
| After selection:  /model [name: model-l|]   Suggestions from the agent:        |
|                   > model-large   model-fast                                   |
+--------------------------------------------------------------------------------+
```

**D6 Quick switcher (Cmd+K or Ctrl+K).** Jumps to a channel, thread, person, agent or command.
Results only from what is visible; recently visited targets first. At most
`ui.quick_switch_max_results` results.

```text
+------------------------------------------------------------------------+
| [Lens] serv|                                                    [esc]  |
+------------------------------------------------------------------------+
| > = server                                            Engineering      |
|   [Thread] Gateway: resume after network change            server      |
|   [A] dev-runner                                            Agent      |
|   (SA) Sam                                                 Person      |
+------------------------------------------------------------------------+
| Tab: Filter  Channels | Threads | People | Agents | Commands           |
+------------------------------------------------------------------------+
```

**D6a Search assistant.** For any typed text the quick switcher shows a last row "Ask the search
assistant: `text`" (Enter on it, or Cmd+Enter or Ctrl+Enter anywhere); the search view D7 has the
button "Ask the search assistant", which is how the phone reaches it from the lens at the top.
The popup is a short conversation: the person describes the chat or development session in
their own words and gets a short list of sessions with place, time and one sentence why, or a
note that the hits are full text; follow-ups ("no, the older one") refine it. A tap opens the
thread at the matching message. On the phone the popup fills the screen. Closing it forgets the
conversation; nothing is stored. Rules: [14-search.md](14-search.md) 4.10.

```text
+------------------------------------------------------------------------+
| [Lens] Search assistant                                         [esc]  |
+------------------------------------------------------------------------+
| the takeover of the tool by the new agent                              |
|   Takeover of the tool                                                 |
|   Projects > tool   Monday 09:30                                       |
|   The thread where the steering session moved to the tool.             |
|   Release 1.4                                                          |
|   Projects > tool   Tuesday 14:02                                      |
|   Full text, without the assistant                                     |
|   Estimate of the assistant, for information only: 0.0012 USD          |
+------------------------------------------------------------------------+
| [What are you looking for?                                ]   [Ask]    |
+------------------------------------------------------------------------+
```

**D7 Search.** Full text across messages, thread titles, file names and transcripts; filters on
the left; results with highlighting and path. The result count counts only what is visible: it
is the number of loaded hits, because the server returns no totals
([14-search.md](14-search.md) 4.3). A search shows one type at a time (messages, threads or
files; a transcript is found as its file), and the filters are those of
[14-search.md](14-search.md) 4.4: the tag is one of the chosen forum, and the agent keeps the
conversations with that agent. A message hit opens its message in the thread, a thread hit
opens the thread, and a file opens the message it is attached to. While the server has not
answered the view says "Searching"; a search the server ended at its time limit asks to narrow
it, and a refused one names the wait.

```text
+--------------------------+------------------------------------------------------------------------+
| Filter                   | [Lens] resume_window                                    [Search]       |
+--------------------------+------------------------------------------------------------------------+
| Space    [all v]         | 14 results, only from channels you may see                             |
| Channel  [all v]         |                                                                        |
| Tag      [all v]         | = server > Gateway: resume after network change                        |
| From     [all v]         |   (A) dev-runner 10:14  ... window **resume_window** is measured       |
| Agent    [all v]         |   from the last heartbeat ...                                          |
| Type     [Messages v]    | # releases > Version 0.4                                               |
| Time     [any v]         |   (RO) Robin yesterday  ... new **resume_window** ...                  |
| Status   [open+done v]   | [load more]                                                            |
| [ ] With files only      |                                                                        |
| Sort     [Relevance v]   |                                                                        |
+--------------------------+------------------------------------------------------------------------+
```

**D8 Settings.** Appearance, notifications, language, keyboard, devices and sessions, sign-in,
privacy, about (version, licenses). Under "Devices and sessions" the person confirms a waiting
device with its code (E4) and adds a device with a pairing code (E5), both with step-up. Under
"Sign-in" the person sees their linked login services, passkeys and the state of the password and
the one-time code, sets a password with a one-time code (two steps: the password typed twice, then
a QR code of the one-time code with its key as text and a code to confirm), adds a passkey where
the platform can create one (the Windows app over Windows Hello, a phone build with a public
domain; elsewhere a hint names the web console) and links a further login service; each change
asks for the step-up the server requires ([08-identity.md](08-identity.md) 2.5, 3.3; design note
[sign-in-methods.md](../design/sign-in-methods.md)). The phone has the same section. Under "Privacy" the
person requests the export of their own data, reads where the request stands and saves the
archive of a completed one, both with step-up ([20-privacy.md](20-privacy.md) 5.1), on the
phone as well. A setting the instance refused to store shows above every section with the reason,
"Send again" and "Discard"; discarding shows the stored value again
([04-sync-protocol.md](04-sync-protocol.md) 13.2 item 5).

```text
+--------------------------+------------------------------------------------------------------------+
| Settings                 | Appearance                                                             |
+--------------------------+------------------------------------------------------------------------+
| > Appearance             | Theme        ( ) System  ( ) Light  (x) Dark                           |
|   Notifications          | Density      (x) Normal  ( ) Compact                                   |
|   Language               | Motion       (x) System  ( ) Full  ( ) Reduced                         |
|   Keyboard               | Enter sends  [x]   (Shift+Enter: new line)                             |
|   Devices and sessions   | Column widths [Reset]                                                  |
|   Privacy                |                                                                        |
|   About                  | Language     [German v]  Time zone [Europe/Berlin v]                   |
|                          | Devices: iPhone (active), Laptop (this device), [Revoke device]        |
|                          | Waiting: Tablet [Enter code]   [Add device]                            |
|                          | Privacy: [x] Crash reports  [x] Performance data  [Export]             |
+--------------------------+------------------------------------------------------------------------+
```

**D9 Notification settings.** Default, quiet hours, content in notifications, level per space,
channel and thread with visible inheritance; time-limited muting. The row "Runs I triggered" is
an explanation of 10.1, not a setting: a question of the person's own run always notifies, its
end or failure follows the level; 13 3.3 has no key for it (docs/DECISIONS.md D-M4-33-4).

```text
+------------------------------------------+--------------------------------------------------------+
| Notifications                            |                                                        |
+------------------------------------------+--------------------------------------------------------+
| Default for new channels                 | ( ) All  (x) Mentions  ( ) Mute                        |
| Runs I triggered                         | Questions always; done or failed by the level          |
| Show content in notifications            | [x] Load text (otherwise only 'New message')           |
| Quiet hours                              | Mon-Fri 19:00-07:00, Sat-Sun all day  [Edit]           |
+------------------------------------------+--------------------------------------------------------+
| Per space, channel and thread            | Level                                                  |
| v Support                                | [All v]                                                |
|     # general                            | [inherits: All]                                        |
|     = requests                           | [Mentions v]                                           |
| v Engineering                            | [Mentions v]                                           |
|     = server > Gateway: resume ...       | [All v]  until [today 18:00 v]                         |
| > Marketing                              | [Mute v]                                               |
+------------------------------------------+--------------------------------------------------------+
```

**D10 Running now (control room).** All active runs that the person may see; stop only where
`run.cancel` is allowed (triggering person, `manage`, owner). Addendum of 2026-10-24 (run
visualization, [design note](../design/run-visualization.md)): the view has the switch "Cards" and
"List"; cards are the default. A card shows agent, path, state, duration, current tool, open
subagents, workflows and background jobs, the stall notice ("no movement since ..."), costs with
the suffix rules below, Stop where allowed, and opens the run graph D14 on click. Cards visible on
the screen are live; a card outside the live budget shows the summary with "live details paused"
(data: [09-agents.md](09-agents.md), section 5.6). "List" shows the rows below and is also the form
for screen readers.

```text
+----------------------------------------------------------------------------------------------------+
| Running now (3)                  [Cards | List]    [Filter: Space v] [Agent v] [mine only]         |
+----------------------------------------------------------------------------------------------------+
| +- dev-runner ---------------------------+  +- dev-runner ---------------------------+             |
| | (o) running  4:12     0,62 USD est.    |  | [!] waiting for you  2:03              |             |
| | server > Gateway: resume after ...     |  | server > Check migration 0012          |             |
| | [.. Bash] go test ./internal/sync/...  |  | Approval waiting                       |             |
| | 2 subagents, 1 background job          |  |                                        |             |
| | [Graph]                        [Stop]  |  | [Graph]                        [Open]  |             |
| +----------------------------------------+  +----------------------------------------+             |
| +- research-bot -------------------------+                                                         |
| | (~) running  31:40                     |                                                         |
| | no movement since 12:41                |                                                         |
| | Research > Weekly report               |                                                         |
| | live details paused                    |                                                         |
| | [Graph]                        [Stop]  |                                                         |
| +----------------------------------------+                                                         |
+----------------------------------------------------------------------------------------------------+
| Organization: sum of active runs 0,80 USD (estimate). Personal runs: information only.             |
+----------------------------------------------------------------------------------------------------+
```

```text
+----------------------------------------------------------------------------------------------------+
| Running now (3)                    [Cards | List]    [Filter: Space v] [Agent v] [mine only]       |
+----------------------------------------------------------------------------------------------------+
| (o) dev-runner     server > Gateway: resume after network change   4:12  62 %  0,62 USD  [Stop]    |
| [!] dev-runner     server > Check migration 0012         waiting for you  2:03  [Open]             |
| (z) research-bot   Research > Weekly report    Waiting for a free slot (4 of 4 in use)  [Open]     |
+----------------------------------------------------------------------------------------------------+
| Organization: sum of active runs 0,80 USD (estimate). Personal runs: information only.             |
+----------------------------------------------------------------------------------------------------+
```

**D11 Terminal.** Sidebar with the group "Hosts" below the spaces; on the right the terminal view
with one tab per own session on the host. The header shows the host, the connection, the badge of
the LLM login, the start of the fingerprint and the time left until
`terminal.max_session_duration`. "Detach" keeps the session running (it can be reattached), "End"
ends it on the host and closes its tab; a tab whose session ended shows only "Close". "Sessions"
lists the own sessions on the host with start, "detached since" and "Reattach", on every device
(FIX-terminal-session-lifecycle). Opening requires confirmation with a passkey or a step-up device key; the dialog
names the host and the profile. All keys go to the shell, except the shortcuts from section 7.

```text
+----------------------------+-------------------------------------------------------------------------------+
| [^] Bothy                  | Build host  [online]  [Organization]  Fp 7KQ2 9XTA ..  Left 11:42     [i]     |
| [Jump to ...  Cmd+K]       | [shell 1 x] [claude: server x] [+ New session v]             [Detach] [End]   |
| (o) Running now       (2)  +-------------------------------------------------------------------------------+
|                            | ~/src/server $ go test ./internal/sync/...                                    |
| > [H] Support              | ok      internal/sync           4.212s                                        |
| v [<>] Engineering         | ok      internal/sync/gateway   1.874s                                        |
|     = server         *     | ~/src/server $ git status --short                                             |
|     # releases             |  M internal/sync/gateway.go                                                   |
|                            | ~/src/server $ _                                                              |
| v Hosts                    |                                                                               |
|   (o) Build host     (2)   |                                                                               |
|   ( ) Linux VM             |                                                                               |
|   (-) Test Windows         |                                                                               |
|       disabled             |                                                                               |
|                            +-------------------------------------------------------------------------------+
| (AL) Alex       [Settings] | End-to-end encrypted | Profile shell | Idle timeout active                    |
+----------------------------+-------------------------------------------------------------------------------+
```

Confirmation on opening and warning on a changed key (24, section 5.5):

```text
+------------------------------------------------------------+  +------------------------------------------------------------+
| Open terminal                                              |  | [!] The host's key has changed                             |
+------------------------------------------------------------+  +------------------------------------------------------------+
| Host      Build host                                       |  | Stored:       7KQ2 9XTA M4PB 1C8D ...                      |
| Profile   (x) shell  ( ) claude [Working folder: server v] |  | Now:          Q0ZJ 55RW 2HNE K7TS ...                      |
| Login     [Organization]  The organization bears the costs |  | Without re-pairing by an owner, this is a sign of an       |
|                                                            |  | attack. Connect only after you have checked the new        |
| Every opening is logged.                                   |  | fingerprint on the host.                                   |
| [Cancel]                  [Confirm with passkey / device]  |  | [Do not connect]                      [Accept new key]     |
+------------------------------------------------------------+  +------------------------------------------------------------+
```

**D12 Live topology.** Lanes per space, run cards with state, tool, badge and costs; below each
card the agent tree of the run (subagents, workflows with their agents, background jobs; addendum
of 2026-11-01); a click opens the thread. The same data as a table via "Table". Normative:
[25-visualization.md](25-visualization.md), section 6.1.
Next to it the tab "Run history" lists the finished runs with their figures; a click opens
their detail with the step tree (addendum of 2026-11-04, 25 6.7).

```text
+----------------------------+-------------------------------------------------------------------------------+
| [^] Bothy                  | Live  [Topology] [Backend] [Delivery] [Executive] [Timeline]                  |
| (o) Running now       (3)  | Space [all v]                       12:04:31  live   [Table] [TV mode]        |
| v Live and statistics      +-------------------------------------------------------------------------------+
|   > Live                   | Engineering | = server   +- dev-runner ------------------+                    |
|     Statistics             |             |            | (o) running  4:12             |                    |
|                            |             |            | [.. Bash] go test             |                    |
| > [H] Support              |             |            | [Org.] 0,62 USD estimate      |                    |
| v [<>] Engineering         |             |            +-------------------------------+                    |
|     = server         *     |             | # releases  (no active runs)                                    |
| v Hosts                    | Support     | = requests +- support-agent ---------------+                    |
|   (o) Build host     (2)   |             |            | [!] waiting_input             |                    |
|                            |             |            | Approval waiting  [Personal]  |                    |
|                            |             |            +-------------------------------+                    |
|                            +-------------------------------------------------------------------------------+
|                            | Last minute: messages 14 | runs 3 | tool calls 41 | errors 0                  |
+----------------------------+-------------------------------------------------------------------------------+
```

**D13 TV mode.** Full screen, dark theme, larger font, no controls; rotates through the selected
views every `viz.tv_rotation_interval`. Costs only with `viz.tv_show_costs`. A key press or a click
ends it. Desktop and web console, not mobile.

```text
+--------------------------------------------------------------------------------------------------------+
|  BOTHY LIVE                        Live topology  (1 of 3)                           12:04   [=  =  =] |
+--------------------------------------------------------------------------------------------------------+
|                                                                                                        |
|   ENGINEERING        server     [ (o) dev-runner    running   Bash      Organization ]                 |
|                      releases   [ (v) research-bot  completed 2 min                  ]                 |
|                                                                                                        |
|   SUPPORT            requests   [ [!] support-agent waiting_input   Approval waiting ]                 |
|                                                                                                        |
|   RESEARCH           (no active runs)                                                                  |
|                                                                                                        |
+--------------------------------------------------------------------------------------------------------+
|   Active runs 3      Tool calls/min 41      Delivery on target [ok]      own measurement               |
+--------------------------------------------------------------------------------------------------------+
```

**D14 Run graph.** Addendum of 2026-10-24 (run visualization,
[design note](../design/run-visualization.md)). Opens from the button "Graph" of the live box
(D3) and from a card of D10. An indented trace view: the agent as the root row, subagents,
workflows and background jobs as child rows with their tools below them, each row with state
(color, icon and word), duration, current tool and cost where known (a child's cost only in
Organization mode, as "Estimate", 6.7); to the right a bar per row on
a shared time axis from the start of the run to now. The graph grows live while the run is
active; a finished run shows its final graph. A node with many finished children shows the newest
and "n earlier steps"; running nodes are never collapsed. Rows can be collapsed and expanded with
the mouse or the arrow keys. "As list" shows the same rows without bars as an outline for screen
readers. Data and derivation: [09-agents.md](09-agents.md), section 5.6; permission `run.read`.

```text
+----------------------------+-------------------------------------------------------------------------------+
| [^] Bothy                  | < Thread   Run graph  dev-runner      (o) running 4:12   0,62 USD est.        |
| (o) Running now       (3)  | server > Gateway: resume after network ...  [As list]  [Stop]                 |
|                            +-------------------------------------------------------------------------------+
| > [H] Support              |                                   0:00      1:00      2:00      3:00     4:00 |
| v [<>] Engineering         | (o) dev-runner                    [==========================================]|
|     = server         *     |   (v) Read  internal/sync/...     [=]                                         |
|                            |   (v) Grep  resume_window           [=]                                       |
|                            |   (o) Subagent  Write test cases      [==============================]>       |
|                            |       (v) Read  gateway_test.go        [=]                                    |
|                            |       (o) Bash  go test ./...                   [===================]>        |
|                            |   (o) Background job  npm test             [============================]>    |
|                            |   (x) Subagent  Check migration      [=======]  failed                        |
|                            |       3 earlier steps [show]                                                  |
+----------------------------+-------------------------------------------------------------------------------+
```

**D15 Forum overview.** Addendum of 2026-10-27 (R-PR-17). Opens with a click on the forum name,
with "All posts" at the end of the forum's group in the sidebar, or pinned with Cmd+Shift+O; shows the
post list of components.md 6 in the content column: the explanation of the kind (6.8), "New chat"
in a project forum or "New post" otherwise, the search in the forum (D7 with the filter of this
channel), the filters Open, Waiting for me, Tags and Sort, and the collapsed "Done (n)" section.
"Pin" keeps it as its own column next to the history (D1 with four columns); the choice is kept on
this device. A click on a post opens its history in the content column, or next to the pinned
overview.

```text
+----------------------------------+-------------------------------------------------+
| [^] Bothy                        | {} server   Project: every post is one agent    |
| [Jump to ...  Cmd+K]             | session of dev-runner in this project           |
| (o) Running now           (2)    | [+ New chat]  [Lens Search in server]  [Pin]    |
|                                  | [Open][Waiting for me][Tags v][Last activity v] |
| v [H] Support                    |                                                 |
|     # general                    | (o) Gateway: resume after network ch..  4 min   |
|       '- Export format       (1) |     dev-runner  [sync]                          |
|     = requests          * (3)    | [!] Check migration 0012               12:41    |
|     # alerts  (muted)            |     [Waiting for you]  [db]                     |
| v [<>] Engineering               | (@) Review: grant wizard               11:58    |
|    >{} server  [+]          *    |     Sam mentions you  [access]                  |
|       '- New chat (draft)        | (z) Search: hits in transcripts        11:20    |
|       '- (o) Gateway: resume a.. | (v) Costs per space                       2 h   |
|       '- [!] Check migration 0.. | (x) Upload limit ...               yesterday    |
|       '- (@) Review: grant.. (1) |     failed: project not ready                   |
|       '- Search: hits in tran..  |                                                 |
|       '- All posts           (1) | > Done (14)                                     |
|   > {} apps                 *    |                                                 |
|     # releases                   |                                                 |
| > [M] Marketing             *    |                                                 |
| > [R] Research                   |                                                 |
|                                  |                                                 |
| (AL) Alex         [Settings]     |                                                 |
+----------------------------------+-------------------------------------------------+
```

**D16 Cloud.** Owners only ([28-cloud-agents.md](28-cloud-agents.md) 21). Opens with "Cloud" in the
group "Live and statistics" of the sidebar, in the content column: the sections as a row of chips
(Overview, Sessions, Accounts, Projects, Monitoring, Settings, Log) and the open section below. The
overview starts with one line that says whether anything needs the owner.

```text
+----------------------------------+-------------------------------------------------+
| [^] Bothy                        | Cloud                                           |
| [Jump to ...  Cmd+K]             | [Overview][Sessions][Accounts][Projects]        |
| Live and statistics              | [Monitoring][Settings][Log]                     |
|   Live                           | [!] 1 thing needs you                           |
|   Statistics                     |     Newest report: Today, 8:59 AM               |
|   Cloud                          | Printer setup            [!] You are needed     |
|                                  |   It is not certain that your message arrived.  |
| v [H] Support                    |   Say whether to send it again.                 |
|     # general                    |   Since: Today, 8:29 AM - Account B             |
|     = requests          * (3)    | Running: 1                                      |
|                                  | Release notes            (o) Running            |
|                                  | Waiting: 1                                      |
|                                  | Accounts                                        |
|                                  | Account A  [Active on your computers] [Cloud]   |
|                                  |   5 hours: 42%   Resets: Today, 11:00 AM        |
|                                  |   7 days: 81%    Resets: Oct 20, 2026           |
+----------------------------------+-------------------------------------------------+
```

### 5.2 Administration (desktop and web console)

Before it is submitted, every changing administration action with step-up shows the confirmation
with passkey or device key ([08-identity.md](08-identity.md)).

The reason the audit log stores is typed by the owner for the security-relevant changes: a grant
(create and revoke), the owner role (add and remove) and the revocation of a device; their
confirmation stays disabled while the reason is empty. The other changes (disable or enable a
person, reject a waiting device, disable an agent) offer the field and send the default text
"Changed in the administration" when it stays empty (AUD-PKG-R2-owner-server).

**A1 People.** List, create (no self-registration, no invitation links), queue of new devices with
the origin of the login.

```text
+------------------------+----------------------------------------------------------------------------+
| Administration         | People                                    [+ Add person]                   |
+------------------------+----------------------------------------------------------------------------+
| > People               | [Lens] Search        Filter: [active v] [Group v]                          |
|   Groups               | (AL) Alex     Owner          2 devices  last seen today                    |
|   Grants               | (SA) Sam      Support (trigger) 1 device  last seen today                  |
|   Devices (1 waiting)  | (RO) Robin    Engineering (trigger) 3 devices yesterday                    |
|   Agents               | (NE) New      waiting for login                                            |
|   Apps                 | ---                                                                        |
|   Audit                | Waiting devices: Sam, 'Pixel', logged in 08:12 via OIDC                    |
|   Statistics           |   [Approve] [Reject]              Key: hardware, attested                  |
|   Instance             |                                                                            |
+------------------------+----------------------------------------------------------------------------+
```

**A2 Create grant with plain-language preview.** Three steps (who, where, level and capabilities).
The preview states the effect in sentences, names newly visible channels and checks I1 before
submitting; a violation is explained, not just rejected ("switch to organization first"). "Who" is
a person, a group, an agent or, while one is installed, an app ([11-extensions.md](11-extensions.md)
section 4). Wherever the administration lets a person be picked, the handle stands next to the
display name, because only the handle is unique, and the step-up of what follows names both
(docs/decisions.d/AUD-adminui-misc-01.md AUD-AM1/1 and AUD-AM1/4).

```text
+----------------------------------------------------------------------------------------------+
| Create grant                                                             Step 3 of 3         |
+----------------------------------------------------------------------------------------------+
| Who          (SA) Sam                     [Person v]                                         |
| Where        Support space  (applies to all channels in it)                                  |
| Level        ( ) read  ( ) write  (x) Trigger agents                                         |
| Capabilities [ ] Approve actions  [x] Upload files  [ ] Export  [ ] Manage                   |
| Until        [x] 31.12.2026      Reason [Support cover Q4                       ]            |
+----------------------------------------------------------------------------------------------+
| Plain-language preview:                                                                      |
|   From now on Sam may read all channels in the Support space, write there and trigger        |
|   the agent support-agent. Sam may upload files. Sam may not approve                         |
|   actions (approval buttons stay disabled). Valid until 31.12.2026.                          |
|   Newly visible for Sam: 3 channels, 214 threads.                                            |
| [!] Check: support-agent runs in Organization mode. The organization bears the costs.        |
| [x] Would be rejected: dev-runner (Personal, only Alex may trigger). Switch first.           |
+----------------------------------------------------------------------------------------------+
| [Back]                                           [Confirm with passkey / device]             |
+----------------------------------------------------------------------------------------------+
```

**A3 Who has access?** Per space or channel: people, groups, agents with effective level and
origin (direct, group, inherited, owner).

```text
+--------------------------------+----------------------------------------------------------------+
| Who has access?                | Space Support > Channel requests                               |
+--------------------------------+----------------------------------------------------------------+
| Person or group                | Level, capabilities and origin                                 |
+--------------------------------+----------------------------------------------------------------+
| (AL) Alex                      | trigger, all capabilities      Owner                           |
| (SA) Sam                       | trigger, files       direct on space Support, until 31.12.     |
| [G] Support team (4)           | write                 group, inherited from space Support      |
| (RO) Robin                     | read                  via group Support team and direct        |
| [A] support-agent              | write (operator)      direct on space Support                  |
+--------------------------------+----------------------------------------------------------------+
| [View as person v]             | [Create grant]  [Revoke]  [History]                            |
+--------------------------------+----------------------------------------------------------------+
```

**A4 View as person.** Read-only; clear frame; every use in the audit log.

Console (M6-04, docs/decisions.d/M6-04.md D-M6-04-3): the console shows structure and access only.
Starting the view from A3 or A1 calls `startViewAs`, which stores the view on the console session;
the console shows the spaces and channels of
the answer as a structure list and the "Not visible" list (the spaces the owner sees and the
person does not), and keeps the banner with name and remaining time on every page until
`endViewAs` or the end time of `getConsoleSession`. A click on a channel opens nothing, because
the console has no content routes (ADR 0028).

Desktop app (M4-27): "View as person" in the access view shows the answer of `viewAsUser` as a
text list of the spaces and channels with level and capabilities, in the frame below, and nothing
in it is a control. Neither app shows the content of a channel as the person sees it; what the
person can see and trigger is checked per channel, not per message. A cancelled step-up closes
the view.

```text
+----------------------------------------------------------------------------------------------+
| [Eye] Viewing as Sam (read-only). Nothing is sent. Logged.                     [Exit]        |
+----------------------------------------------------------------------------------------------+
| Sidebar as Sam sees it:           v Support (# general, = requests, # alerts)                |
|                                   > Research (# reading-club)                                |
| Not visible for Sam: Engineering, Marketing                                                  |
| Per channel: level and capabilities as text; a click opens no content.                       |
+----------------------------------------------------------------------------------------------+
```

**A5 Agents with backend switch and costs.** Reported mode from the heartbeat next to the
configured mode; switching with reason and step-up; explanation of why Personal is not possible
right now (I1).

The agent list has "Add adapter agent" for the agent of a runner, of Hermes or of an adapter of
one's own: name, handle, adapter kind and an optional description. The agent starts with the
backend Organization and the tool class Chat, and its page opens, where its token is created. The
page of such an agent shows its tool class with what the runtime may do
([07-permissions.md](07-permissions.md) 2.11) and "Change tool class" (a reason is required), its
features with "Edit features" (the switches and the default model of `agent_operator_config.v1`,
[09-agents.md](09-agents.md) 2.2), and its status with "Disable" (the confirmation says that its
tokens, connections and runs end) and "Enable" (its tokens stay revoked; a refusal by I1 is
explained). A built-in agent keeps the actions of 6.20 item 6 and has "Enable" once it is
disabled. All of these are owner actions with step-up; when the server refuses one with `403`,
the page hides them.

```text
+--------------------------------+----------------------------------------------------------------+
| Agents                         | support-agent                                 [online]         |
+--------------------------------+----------------------------------------------------------------+
| > support-agent  [Org.]        | Adapter      hermes        Reported mode: Organization         |
|   dev-runner     [Pers.]       | Operates     space Support (default), # alerts                 |
|   research-bot   [Org.]        | Backend      (x) Organization  ( ) Personal                    |
|                                |              Switching needs reason and confirmation.          |
| [Switch all ...]               |              Personal only works if exactly one person         |
|                                |              may trigger (I1). Today: 5 people.                |
|                                | Costs 30 days  41,20 USD (estimate)  [by space v]              |
|                                |   Support 38,10   Marketing 3,10      [Reconcile]              |
|                                | Tokens [Create token]   Commands (6)   Presence history        |
+--------------------------------+----------------------------------------------------------------+
```

The button [Reconcile] is not built: no app calls `reconcileCosts` (ADR 0055 item 5, action
`cost.reconcile`), so the amounts of runs are corrected through the API or an app such as the
cost reconciler, and stay "estimate" without one (plan row V3-60).

**A6 Audit.** Filterable by action, person, result, resource, time range; check of the hash chain.
Export of a time range as the server's NDJSON with hashes (verifiable offline) and as CSV, which
the device converts from the same stream. An export that fails before the server sent a byte (a
cancelled step-up, a refusal, no connection) saves no file and says the reason; an export that
breaks off later keeps what arrived and says that the file is incomplete
(docs/decisions.d/AUD-adminui-misc-01.md AUD-AM1/2).

```text
+----------------------------------------------------------------------------------------------------+
| Audit   Filter: [Action v] [Person v] [Result: all v] [Time range v]       [Check chain]           |
+----------------------------------------------------------------------------------------------------+
| Time    Who       Action                    Result    Resource          Reason                     |
| 10:24   Alex      interaction.create        allowed   Card in server    approve_actions            |
| 10:20   Sam       interaction.create        denied    Card in server    missing capability         |
| 09:58   Alex      grant.create              allowed   Space Support     Cover Q4                   |
| 09:57   Alex      auth.step_up              allowed   Session laptop                               |
| 08:12   Sam       agent.invoke              denied    Run 0193..        Personal: not holder       |
+----------------------------------------------------------------------------------------------------+
| Chain checked up to no. 18 402: unchanged.  [Export] [Export as CSV]  (owner, step-up)             |
+----------------------------------------------------------------------------------------------------+
```

**A7 Statistics.** Metric tiles, runs per day, costs per agent and space, failure reasons. Values
from the server; the console shows the same view at full width. Not built (plan row V3-28):
the button [Export], the tile "Mean duration" across all agents (the duration is shown per agent)
and the tile "Waiting for people" (D-M6-06-1).

```text
+----------------------------------------------------------------------------------------------------+
| Statistics  Time range [30 days v]  Space [all v]                         [Export]                 |
+----------------------------------------------------------------------------------------------------+
| + Runs -----------+ + Costs (Org.) ----+ + Mean duration --+ + Waiting for people --+              |
| | 1 284           | | 41,20 USD        | | 3 min 10 s       | | 12 open              |             |
| | +8 % vs prev.   | | Estimate         | | p95 18 min       | | oldest 2 days        |             |
| +-----------------+ +------------------+ +------------------+ +----------------------+             |
| Runs per day (stacked by result)             Costs per agent                                       |
|   ::::::::::::::::::::::::::::::::::::      support-agent  ##########  38,10                       |
|   done / failed / canceled                  research-bot   #           3,10                        |
| Failure reasons: project not ready 9, backend mismatch 2, time limit 1                             |
+----------------------------------------------------------------------------------------------------+
```

**A8 Hosts.** Owner only. Create a host with name, optional assignee and reason; one-time
pairing code with a command for the host; confirmation by typing the first
`terminal.fingerprint_confirm_chars` characters of the fingerprint that `bothy-host pair` shows there;
mandatory questions about the LLM login (I6) and the server host; mapping of each person to their own
session user on the host, as a choice from the names that the host reports
(`hosts.reported_session_users`; without a mapping no terminal, SR12); per session user its
work folders of the profile `claude` (ruling T13); check results of `bothy-host doctor`
with each session user or former session user that the message names (rule for names: HD6, HD10,
HD11 and HD9) and the person mapped to it, even when the
host is disconnected after a refused start ([24](24-terminal.md), section 2.2); the open terminal
sessions with person, device, profile, start and state, each with "End" and a required reason
(`terminal.close`, no step-up); disable, re-pair, retire. Every other change with step-up and reason.

```text
+------------------------+----------------------------------------------------------------------------+
| Administration         | Hosts > Build host                              [active]  [Disable v]      |
+------------------------+----------------------------------------------------------------------------+
|   People               | Assignee      (RO) Robin                                   [Change]        |
|   Groups               | Platform      macOS, host service 1.2.0         connected since 07:58      |
|   Grants               | Fingerprint   7KQ2 9XTA M4PB 1C8D ...   Key generation 2                   |
|   Devices              | LLM login     (x) Organization  ( ) Personal of [Person v]  ( ) None       |
|   Agents               |               Personal: only this person may open a terminal here          |
| > Hosts (3)            |               (I6), not even other owners.                                 |
|   Apps                 | Server host   ( ) yes  (x) no    Report of the host service: no            |
|   Audit                | Checks        HD1 ok  HD2 ok  HD3 ok  HD4 ok  HD5 ok  HD6 ok  HD7 warning  |
|   Statistics           |               HD8 ok  HD9 ok  HD10 ok  HD11 failed: bothy-s-alex           |
|   Instance             | Profiles      shell, claude                                                |
|                        | Grants        (RO) Robin  terminal   effective (assignee)                  |
|                        |               (SA) Sam    terminal   not effective: not assignee (SR10)    |
|                        | Session users (RO) Robin: bothy-s-robin   Work folders: server, apps       |
|                        |               (AX) Alex (Owner): bothy-s-alex   Work folders: none         |
|                        |               reported, not mapped: bothy-s-sam            [Map]           |
|                        |               without a session user no terminal (SR12)                    |
|                        | [Re-pair]  [Sessions (2)]  [Retire]                                        |
+------------------------+----------------------------------------------------------------------------+
```

Pairing a new host:

```text
+----------------------------------------------------------------------------------------------+
| Pair host                                                                Step 2 of 3         |
+----------------------------------------------------------------------------------------------+
| Run on the host as the user of the host service (one-time code, expires soon):               |
|   bothy-host pair --server https://chat.example.com --code bothy_hpc_EXAMPLE...              |
| [Copy]                                                           Expires in 14:12            |
+----------------------------------------------------------------------------------------------+
| Step 3: Type the fingerprint from the host (first characters) [7KQ2 9XTA]                    |
|            LLM login on this host  ( ) None  ( ) Personal  ( ) Organization                  |
|            Does the server run on this host?  ( ) yes  ( ) no                                |
|            Session user per person: [Person v] -> [reported name v]  [+]                     |
|            (only names that the host reported during pairing)                                |
+----------------------------------------------------------------------------------------------+
| [Back]                                           [Confirm with passkey / device]             |
+----------------------------------------------------------------------------------------------+
```

### 5.3 iPhone

Navigation stack: spaces -> channel or post list -> history; a thread row in the spaces list opens
the history directly. Back by swiping from the edge.
Input at the bottom with spacing to the safe areas. Touch targets `density.target-min` (context
`touch`). A push opens the thread directly at the message.

**M1 Spaces.** Open posts and threads nested under their channel with the rules of 6.8 and the
"+" action at forum rows (addendum of 2026-10-27, D-SB-13). A tap on a thread row opens M3
directly; a tap on the forum name opens the post list M2.

```text
+--------------------------------------+
| [^] Bothy                    [Lens]  |
| (o) Running now               (2)    |
| v [H] Support                        |
|      # general                       |
|    | = requests           * (3)      |
|      # alerts                        |
| v [<>] Engineering                   |
|      {} server     [+]      *        |
|        '- New chat (draft)           |
|        '- (o) Gateway: resume ..     |
|        '- [!] Check migration ..     |
|        '- All posts                  |
|    > {} apps                *        |
| > [M] Marketing             *        |
|                                      |
+--------------------------------------+
| [Spaces] [Mentions] [Running] [Me]   |
+--------------------------------------+
```

**M2 Post list.**

```text
+--------------------------------------+
| < Support      = requests       [+]  |
| [Open][Waiting for me][Tags]         |
+--------------------------------------+
| (o) Gateway: resume after netw..     |
|     dev-runner [sync]      4 min     |
| [!] Check migration 0012             |
|     [Waiting for you]      12:41     |
| (@) Review: grant wizard             |
| (v) Costs per space         2 h      |
|                                      |
| > Done (14)                          |
+--------------------------------------+
```

**M3 History with compact live box.** Stop is always reachable at the end of the live box
row; tapping opens the full live box as a sheet. Approval buttons stacked at full width. The sheet
has a button "Graph" that opens M12 (addendum of 2026-10-24).

Density of the phone thread: addendum of 2026-10-31 (R-PR-32, M5-17). Reason: owner screenshots
of 2026-10-31 (iPhone, a thread in a development forum while Claude Code ran): the message text
started about a quarter of the screen width from the edge, the input's text area was a small box
in the middle of the input with a separate "+" and microphone beside it, and the back link, the
title, the operator line and the two-line live box took a large part of the height. On iPhone and
Android:

1. **Messages use the full width.** The content starts at the row padding; a small avatar
   (`size.avatar-sm`) leads the header line of a group's first message, and continuation messages
   align with that content (`density.message-gutter` 0 in the density `touch`).
2. **One-line header.** Back button, title (one line, cut at its end) and the one overflow menu,
   whose first line names the operator; the page has no back bar above it. While the person
   scrolls towards older messages the header collapses and gives its height to the history;
   scrolling back or reaching the newest message shows it again. With a screen reader or switch
   control it never collapses. While a thread is loading or not found the page keeps its back bar.
3. **One-line live box.** State icon, state, run time and status line in one line cut at its end,
   Stop at the end; a tap opens the full box as a sheet.
4. **Input.** The text field fills the input from the attachment button to the microphone, which
   sits inside the input before Send; the text starts at the left, a tap anywhere on it focuses
   it, it grows to `ui.composer_max_lines` lines and then scrolls. The templates are an entry of
   the attachment menu. Insets follow `density.composer-inset-*` and `density.composer-pad-x`.
   Every button keeps `density.target-min`.

```text
+--------------------------------------+
| <  Gateway: resume after net...  ... |
+--------------------------------------+
| (o) Running 4:12 go test ./int.. [S] |
+--------------------------------------+
| [A] dev-runner 10:16                 |
| Approval needed: go test ...         |
| [          Allow once          ]     |
| [       For this session       ]     |
| [            Deny              ]     |
| (A) Alex 10:22                       |
| Please include expired threads.      |
+--------------------------------------+
| [Clip] Follow-up to dev-r.. [Mic][>] |
+--------------------------------------+
```

**M4 Large components.** Like M3: buttons at full width, forms as a sheet with keyboard; selection
as the system picker.

**M5 Record voice message.** Press and hold the microphone; swiping left discards, swiping up
locks the recording; releasing sends. Maximum duration `voice.max_duration` ([12-files.md](12-files.md), delivered by `instance.read`); a
notice before it runs out.

```text
+--------------------------------------+
| < server   Gateway: resume ...       |
|                                      |
|                                      |
+--------------------------------------+
|   ( * )  0:17   Recording            |
|   ||||||||||| ||||| ||||||           |
|                                      |
|   <- swipe to discard                |
|   ^  swipe up to lock                |
|   [Release = send]                   |
+--------------------------------------+
| [Press and hold Mic]                 |
+--------------------------------------+
```

**M6 Share from other apps (choose target).** Separate sheet of the Share Extension: preview,
comment, target from recently used threads and channels with write permission, search for more.
Sending goes directly; without network the entry lands in the app's queue.

```text
+--------------------------------------+
| Cancel      Share to       [Send]    |
+--------------------------------------+
| [Image] screenshot.png  1,2 MB       |
| Comment [See error above         ]   |
+--------------------------------------+
| Target                               |
| > = server > Gateway: resume ..      |
|   = requests (new post)              |
|   # general                          |
|   [Lens] Search others ...           |
+--------------------------------------+
| Only targets with write permission.  |
+--------------------------------------+
```

**M7 Offline.** Banner at the top; waiting messages with "sending"; permanent errors with
reason and buttons; nothing is discarded silently.

```text
+--------------------------------------+
| < server   Gateway: resume ...       |
| [Cloud] Offline. 1 message waiting   |
+--------------------------------------+
| (AL) Alex 10:22 {..}                 |
|  Please include expired threads.     |
| (AL) Alex                            |
|  And summarize afterwards.           |
|  {z} sending                         |
| (AL) Alex                            |
|  Attachment too large. {x} failed    |
|  [Retry] [Edit] [Discard]            |
+--------------------------------------+
| [+] Message (will be sent later)     |
+--------------------------------------+
```

**M8 Terminal with extra keys bar.** Full-screen view of a session. Above the system keyboard
sits the extra keys bar: Esc, Tab, Ctrl, Alt, arrows, `|`, `~`, `/`, `-`. Ctrl and Alt
act once for the next key; tapping twice holds them until the next tap (indicator
filled). With a hardware keyboard the app hides the bar. Swiping with two fingers scrolls
the scrollback; a long press selects text for copying. When the app goes to the background, it
detaches the session (it keeps running on the host) and hides the view in the app switcher; back
in the app it reattaches within `terminal.quick_reattach_window` without a new confirmation,
after that with Face ID or fingerprint.

```text
+--------------------------------------+
| < Hosts     Build host      [Org.]   |
| shell 1  v   Left 11:42   [Detach]   |
+--------------------------------------+
| ~/src/server $ git status            |
| On branch main                       |
| nothing to commit, working tree clean|
| ~/src/server $ tail -f run.log       |
| 12:04:31 sync: resume ok             |
| 12:04:32 sync: catch-up 14 events    |
| _                                    |
+--------------------------------------+
| [Esc][Tab][Ctrl][Alt] [<][^][v][>]   |
| [ | ] [ ~ ] [ / ] [ - ]     [Keybd.] |
+--------------------------------------+
|  q  w  e  r  t  z  u  i  o  p        |
|   a  s  d  f  g  h  j  k  l          |
|  [^]  y  x  c  v  b  n  m  [<-]      |
|  [123]   [    Space     ]   [Enter]  |
+--------------------------------------+
```

**M9 Hosts and sessions.** List of the hosts that the person may see, with connection,
badge of the LLM login and own sessions; tapping a session attaches.

```text
+--------------------------------------+
| < Me         Hosts                   |
+--------------------------------------+
| (o) Build host           [Org.]      |
|     shell 1     detached  3 min ago  |
|     claude: server   active          |
|     [+ New session]                  |
| ( ) Linux VM             [None]      |
|     offline since 08:12              |
+--------------------------------------+
| Fingerprint and login: [i]           |
+--------------------------------------+
```

**M10 Live.** The same views as D12 from `bothy_viz` in density `touch`, one tab per view:
topology, run history (addendum of 2026-11-04), backend, delivery, executive, timeline. The
topology stacks the lanes vertically;
tapping a run card opens the thread. Every view has the table view. The live stream
runs only in the foreground. No TV mode. Normative: [25-visualization.md](25-visualization.md),
section 6.

```text
+--------------------------------------+
| < Me    Live      12:04:31   live    |
| [Topo][Backend][Deliv.][Exec][Time]  |
+--------------------------------------+
| Engineering                          |
|  = server                            |
|   +- dev-runner -------------------+ |
|   | (o) running 4:12   [.. Bash]   | |
|   | [Org.] 0,62 USD estimate       | |
|   +--------------------------------+ |
| Support                              |
|  = requests                          |
|   +- support-agent ----------------+ |
|   | [!] waiting_input              | |
|   | Approval waiting  [Personal]   | |
|   +--------------------------------+ |
+--------------------------------------+
| Last minute: runs 3 | errors 0       |
| [Table]                              |
+--------------------------------------+
```

**M11 Running now (control room).** Addendum of 2026-10-24 (run visualization). D10 in density
`touch` from the tab "Running": cards in one column, the switch "Cards" and "List", filters as a
sheet. A tap on a card opens M12; Stop where allowed. Visible cards are live only while the app is
in the foreground. Data: [09-agents.md](09-agents.md), section 5.6.

```text
+--------------------------------------+
| Running now (3)      [Cards | List]  |
| [Space v] [Agent v] [mine only]      |
+--------------------------------------+
| +- dev-runner ---------------------+ |
| | (o) running 4:12  0,62 USD est.  | |
| | server > Gateway: resume ...     | |
| | [.. Bash] go test ./...          | |
| | 2 subagents, 1 background job    | |
| |                         [STOP]   | |
| +----------------------------------+ |
| +- research-bot -------------------+ |
| | (~) running 31:40                | |
| | no movement since 12:41          | |
| +----------------------------------+ |
+--------------------------------------+
| [Spaces] [Mentions] [Running] [Me]   |
+--------------------------------------+
```

**M12 Run graph.** Addendum of 2026-10-24 (run visualization). D14 in density `touch`: the same
rows, indented, with a narrow time bar below each label; in landscape the bars stand beside the
labels on the full time axis. A tap on a row collapses or expands it; "As list" as in D14.

```text
+--------------------------------------+
| < Running   Run graph   [As list]    |
| (o) dev-runner  4:12  0,62 USD est.  |
+--------------------------------------+
| (o) dev-runner                       |
|     [==============================] |
|   (o) Subagent  Write test cases     |
|       [   ===================>     ] |
|     (o) Bash  go test ./...          |
|       [          ==========>       ] |
|   (o) Background job  npm test       |
|       [      ==================>   ] |
|   (x) Subagent  Check migration      |
|       [ =====                      ] |
|   3 earlier steps [show]             |
+--------------------------------------+
| [STOP]                               |
+--------------------------------------+
```

**M13 Emergency.** Addendum of 2026-10-25 (M5-09; R-PR-07). The entry "Emergency" under Me
shows only for an owner or for a person who manages at least one space (the owner flag of
`getMe` and the capability `manage` the server reported for a space). It lists people with a
search; a person shows their devices with "Revoke" and "Disable person" (owners only) and their
access grants with "Revoke" (the grants the server lists for the caller). Each action opens a
sheet that says what happens and that it takes effect at once; the button names the step-up
("Confirm with Face ID", on Android the fingerprint or screen lock), and a cancelled step-up
sends nothing. Stopping a run stays in the live box (M3) and in Running now (M11). Nothing else
of the administration is on the phone.

```text
+--------------------------------------+
| < Emergency                          |
| (SA) Sam  @sam  [Active]             |
| [        Disable person            ] |
| Devices                              |
| Pixel  Android  today 08:12 [Revoke] |
| Access grants                        |
| Space Support                        |
| Write, until Dec 31, 2026            |
|                             [Revoke] |
+--------------------------------------+
| Revoke the access grant for Sam?     |
| [!] The access grant of Sam on Space |
|     Support is revoked at once.      |
| [Reason                            ] |
| [      Confirm with Face ID        ] |
| [             Cancel               ] |
+--------------------------------------+
```

**M14 Cloud.** The entry "Cloud" under Me shows only for an owner whose server has the cloud
agents. The overview of D16 comes first and lists the other sections as rows; each section and
each session is a page of its own on the stack of Me.

```text
+--------------------------------------+
| < Me                                 |
| Cloud                                |
| [!] 1 thing needs you                |
|     Newest report: Today, 8:59 AM    |
| Printer setup    [!] You are needed  |
|   It is not certain that your        |
|   message arrived. Say whether to    |
|   send it again.                     |
| Running: 1                           |
| Release notes    (o) Running         |
| Accounts                             |
| Account B                    [Cloud] |
|   5 hours: no reading                |
|   7 days: 17%                        |
| Sessions                           > |
| Accounts                           > |
+--------------------------------------+
```

### 5.4 Android

Same screens as iPhone, with Android controls: system back, top app bar, notification
channels of the system, sharing via the system share sheet into the same target selection. In
the terminal (M8), system back detaches the session instead of ending it; the extra keys bar is
the same.

```text
+--------------------------------------+
| [<-] Gateway: resume ...   [:]       |
+--------------------------------------+
| (o) Running 4:12 62 %      [STOP]    |
| ...                                  |
+--------------------------------------+
| System back: to the post list        |
| Notification channels in the         |
| system settings: Mentions,           |
| Questions, All messages, Runs        |
| Share: system sheet -> app ->        |
|   same target sheet as iOS           |
+--------------------------------------+
```

### 5.5 Web console (administration, statistics and terminal)

Same administration screens as A1 to A8, the views from D12 and D13 and the terminal from D11,
navigation on the left. No chat (ADR 0028); links to threads open the app via deep link (build
state: discovery names no link into the apps yet, so the console shows the thread ID with a copy
action, D-M6-02-7). The run
graph D14 and the control room D10 are not part of the console (addendum of 2026-10-24): both
show run content that the console, without chat, has no place for; D12 stays its live view. The run
history of D12 (addendum of 2026-11-04, 25 6.7) is part of the console with its detail and step
tree, as the owner asked for every client that shows the live topology; its jumps show "Open in
the app". The terminal
opens only after confirmation with a passkey with user verification; other step-up methods of the
console do not count for it ([ADR 0070](../adr/0070-terminal-in-the-web-console.md)). The page
"Sign-in" at the end of the navigation is the section "Sign-in" of D8 in the console: the passkey
comes from the browser, and a link with a further login service returns on
`/console/sign-in/callback`.

```text
+--------------------------+------------------------------------------------------------------------+
| [^] Bothy console        | Statistics                    Logged in: Alex (passkey)                |
+--------------------------+------------------------------------------------------------------------+
|   Live                   | (like desktop statistics, full width)                                  |
| > Statistics             |                                                                        |
|   Hosts and terminal     | No chat in the browser. Links in threads open the app:                 |
|   People                 | [Open in the app]  (deep link)                                         |
|   Groups, grants         |                                                                        |
|   Devices                | Terminal: opens only with passkey; pinned host keys are kept in        |
|   Agents, costs          | the storage of this browser and are deleted at logout.                 |
|   Apps, webhooks         |                                                                        |
|   Audit                  |                                                                        |
|   Import                 |                                                                        |
|   Instance, branding     |                                                                        |
|   Status                 |                                                                        |
|   Sign-in                |                                                                        |
+--------------------------+------------------------------------------------------------------------+
```

### 5.6 Onboarding and sign-in (all apps)

Screens E1 to E7 apply equally to desktop, iPhone and Android; the flows behind them are in
[08-identity.md](08-identity.md). On the phone they fill the screen; on the desktop they appear
as a card in the center of an empty window with the branding of the instance. The wireframes show
the phone form, E2 also the desktop form. The web console uses only E2 and E7: it has
no device confirmation, but requires a step-up after the login (08, section 7.5).

Rules for all onboarding screens:

- No content of the instance before the login, only name, logo and accent from
  `getDiscovery` (`branding`).
- Every code is set in groups, in a mono font (`font.family.mono`), can be copied and
  is read character by character by the screen reader. Input fields for codes accept pasting and
  ignore case, spaces and hyphens (08, section 3.2).
- Remaining times appear as text, not only as bars; the screen reader announces them at most once
  per `a11y.live_announce_min_interval`.
- Error texts name the cause and the next step; the response to a wrong code is
  always the same (08, section 3.2).
- Keyboard: Enter triggers the main action, Esc goes back one step; the focus order follows the
  reading direction.

**E1 Server address (first start).** One field for the address of the instance. "Connect" calls
`getDiscovery`. Results: on to E2; "No instance at this address" (no
valid response); "Certificate invalid" (no continue, no exception button); "Instance not set up
yet" on `setup_required` with a pointer to the setup wizard on the host
([16-operations.md](16-operations.md), section 3.1); "App too old" below `min_client_versions` with the
update path ([18-release.md](18-release.md)). The app remembers the address; a second server is
not planned (B13).

Start (addendum of 2026-11-11, [15-client-architecture.md](15-client-architecture.md) section 9):
until the app knows its first screen it shows the card with the mark of the product alone, without
the field and the button of E1. With the stored login of an active device the first screen is the
main view from the local data, before the instance is asked (3.6); otherwise E1. When the app
cannot read the local data of a stored login, E1 says so and offers "Reset local data": the app
deletes the local database and the file cache of this device, keeps the login and loads
everything again from the instance; messages and drafts that were not sent yet are lost.
On Windows, when the device key of the stored login cannot be used right now (a security chip that
is not ready yet after the boot), E1 says so, goes on by itself once the key answers, and offers
"Log in again", which registers the device anew (docs/decisions.d/FIX-WIN-KEY-WIPE.md).

```text
+--------------------------------------+
|                                      |
|              [Logo]                  |
|   Connect to your instance           |
|                                      |
|   Server address                     |
|   [https://chat.example.com      ]   |
|                                      |
|   [          Connect            ]    |
|                                      |
|   Instance not set up yet:           |
|   The owner sets it up on the        |
|   host (install.sh). [More]          |
+--------------------------------------+
```

**E2 Login.** Name and logo of the instance at the top. Below them, one button per provider from
`auth_providers` with its `name`: OIDC opens the system browser (08, section 14.1); a proxy provider
(`trusted_header`) logs in without input (08, section 2.4). If a `local` driver is active: a field
for the login name, "Log in with passkey" (native apps only with a public domain, 08,
section 2.5) and, if `local_password_enabled`, "Password and one-time code" with a second step for
the TOTP code (autofill for the system's one-time codes on). At the bottom always "I have an
enrollment code" (E3) and "Pair with another device" (E5). If no method exists, it says
"No login is set up for this instance" with a pointer to the owner.

```text
+--------------------------------------+
| < Server        chat.example.com     |
+--------------------------------------+
|              [Logo]                  |
|        Log in to Team Chat           |
|                                      |
|   [   Log in with Company SSO    ]   |
|   -------------- or --------------   |
|   Login name  [alex             ]    |
|   [     Log in with passkey      ]   |
|   [  Password and one-time code  ]   |
|                                      |
|   I have an enrollment code          |
|   Pair with another device           |
+--------------------------------------+
```

Desktop: the same card in the center; the sidebar stays empty until the login succeeds.

```text
+------------------------------------------------------------------------------------+
|                                                                                    |
|                    +----------------------------------------+                      |
|                    |                [Logo]                  |                      |
|                    |        Log in to Team Chat             |                      |
|                    |   [     Log in with Company SSO      ] |                      |
|                    |   ---------------- or ---------------- |                      |
|                    |   Login name [alex                   ] |                      |
|                    |   [       Log in with passkey        ] |                      |
|                    |   [    Password and one-time code    ] |                      |
|                    |   Enrollment code   Pair device        |                      |
|                    |   Server: chat.example.com  [Change]   |                      |
|                    +----------------------------------------+                      |
|                                                                                    |
+------------------------------------------------------------------------------------+
```

**E3 Redeem enrollment code.** For the first device and for recovery (08, section 3.2).
First the code, then the method that the instance offers: "Create passkey" (where the app can
create one), "Use this device" or "Link with login service" (OIDC or proxy). A redeemed code makes
this device `active` immediately; the app goes straight to the main view. A password with a
one-time code is set afterwards under Settings, Sign-in (D8), because the API sets no password
while a code is redeemed (docs/decisions.d/M4-18.md D-M4-18-9); on a device with nothing to
confirm with yet it needs no step-up (08, section 2.5).

```text
+--------------------------------------+
| < Login        Enrollment code       |
+--------------------------------------+
|   Code from the owner                |
|   [en_ 7K2M-9QXA-...            ]    |
|                                      |
|   How do you want to log in?         |
|   (x) Create passkey                 |
|   ( ) Use this device                |
|   ( ) Link with Company SSO          |
|                                      |
|   [          Continue           ]    |
|   The code is valid once.            |
+--------------------------------------+
```

**E4 Device waiting for confirmation.** After a login on a new device (08, section
5.2). The confirmation code appears large in the center (`auth.device_verification_code_digits`
digits), below it the instructions: type in the code on an active device under Settings, Devices,
or ask an owner. The remaining time until `auth.device_pending_ttl` appears as text.
"Cancel" logs out and deletes the keys of the device. The app polls the state; after the
confirmation it goes to the main view, after rejection or expiry to E7.

```text
+--------------------------------------+
|     Device waiting for confirmation  |
+--------------------------------------+
|                                      |
|           4 8 1   2 0 7              |
|                                      |
|   Type this code on one of your      |
|   active devices: Settings,          |
|   Devices and sessions, Confirm.     |
|   No active device: ask the owner.   |
|                                      |
|   Valid for 23 more minutes          |
|   [          Cancel             ]    |
+--------------------------------------+
```

**E5 Pair with another device.** The new device shows a pairing code with
`auth.pairing_code_chars` characters and the remaining time until `auth.pairing_code_ttl` (08, section
5.3). On the active device, "Add device" (D8, Devices and sessions) opens a field for the
code and the step-up. After that the new device is `active`.

```text
+--------------------------------------+
| < Login        Pair device           |
+--------------------------------------+
|   On an active device:               |
|   Settings > Devices >               |
|   Add device, then enter:            |
|                                      |
|           HQ7P - 3MXR                |
|                                      |
|   Valid for 4 more minutes           |
|   [          New code           ]    |
+--------------------------------------+
```

**E6 App lock.** After `client.app_lock_after` without use and at start, if the person has turned
it on or `security.app_lock_required` applies (08, section 9). The content is
hidden, also in the app switcher. A button calls the system's biometrics or device PIN; after
a failure the lock stays with "Try again". "Log out" leads to E7 and deletes the
local data. The lock detaches terminal sessions (they keep running on the host, 5.3, M8).

```text
+--------------------------------------+
|                                      |
|              [Logo]                  |
|           Team Chat is locked        |
|                                      |
|   [    Unlock with Face ID      ]    |
|                                      |
|              Log out                 |
+--------------------------------------+
```

**E7 Logged out.** After logout, revocation of the device, expiry of the session
(`auth.session_max_age`), disabling of the person, rejection in E4 or the loss of a device key
(08, section 5.4). The reason appears as text
(`devices.revoke_reason` or the code of the session, without internal names), together with the
sentence "The data of this device has been deleted" (04, section 8.5, R-SY-14) and "Log in again"
(E2). For a disabled person there is no login button, only "Contact the owner". When a part of the
data could not be deleted, the sentence says so instead and names the next start, at which the
app deletes the rest (addendum of 2026-11-11, 15 section 9). After the expiry of the session
(`refreshRejected`) the app deletes the data the same way but keeps the device keys and the device
ID: "Log in again" signs in the same device, which the server takes back as active (08 5.1), so
it never waits for approval again. Only a revocation, a rejection in E4 or a lost key deletes the
device itself (AUD-PKG-R2-owner-server, replaces this part of D-M4-18-2).

```text
+--------------------------------------+
|                                      |
|   You are logged out.                |
|   Reason: This device was revoked    |
|   by another device.                 |
|                                      |
|   The data of this device has        |
|   been deleted.                      |
|                                      |
|   [         Log in again        ]    |
+--------------------------------------+
```

## 6. Interaction rules

### 6.1 Done and reopening

- "Done" (`thread.close`) in the thread header, in the context menu of the post list and via shortcut.
- Done posts are at the bottom in the section "Done (n)", collapsed by default; the
  collapse state is personal per forum.
  The collapse state is kept per forum on each device in the local database and is not
  synchronized, because 11 has no setting key for it (docs/DECISIONS.md D-M4-19-4).
- A new message in a done thread reopens it (`thread.reopen` implicitly). The
  history shows a system line "Reopened by message from Sam". A system line itself does not
  reopen a done thread ([03-data-model.md](03-data-model.md), R-DM-42).
- The word "done" as a message is not a command; the way is the button or a command that an
  agent registers.

### 6.2 Live box

- While a run is active, the live box is pinned at the top of the thread; at the end it collapses
  into one line at its place in the history ("Ran 28 min · 3 agents · USD 1.20 estimate").
- Expanding loads the run document; during the run, changes arrive only while the
  thread is visible (focus, [04](04-sync-protocol.md) section 11).
- Stop asks for no confirmation; it is harmless and must be fast.
- Stop is one action with an outcome wherever a run offers it (the live box, "Running now" D10
  and M11, the run graph, `/stop`; addendum of 2026-11-12,
  docs/decisions.d/AUD-client-misc-01.md, ruling AUD-CM01/3; reason: a refused Stop was shown
  nowhere and stayed in the outbox): one activation sends one `cancelRun` through the outbox, and
  no view offers a second Stop while that one is on its way or after it was accepted. A refusal
  shows its reason and Stop is offered again. Without a connection the Stop waits and goes out
  when the connection is back.
- The button "Graph" opens the run graph (D14, M12) with the same document; it follows the same
  focus rule (addendum of 2026-10-24).
- A stall after `run.stall_after` shows a notice in the live box, no push.
- Follow-ups: during an active run, the input is labeled "Follow-up to <agent>". The trigger state
  of the message changes to "Follow-up delivered" as soon as the adapter has handed it over.
- Retry (addendum of 2026-10-30, [09](09-agents.md) 5.7): the line of a `failed` or `cancelled` run
  that is the newest run of its thread has a button "Retry" (German "Erneut versuchen") on the
  desktop apps (macOS, Windows) and the mobile apps (iOS, Android). It starts a new run of the
  same agent for the same message through the outbox (`retryRun`), without writing the message
  again; one activation sends once, and the button stays disabled while the request runs and
  after it was accepted. A refusal shows its reason (for example "The agent of this thread no
  longer works in this channel"). After `interrupted` and `stale` the line keeps "Send again"
  for the person who triggered (09 5.5) instead.

### 6.3 Trigger state as icons

Instead of status emoji, the triggering message shows an icon with a label in the tooltip and in
the screen reader label. Icons and colors: [components.md](../design/components.md) section 5.

| `trigger_state` | Meaning for the person |
|---|---|
| `received` | The server has accepted the message. |
| `queued` | A run has been created and is waiting. |
| `working` | The agent is working. |
| `done` | The run is finished. |
| `failed` | Triggering or the run has failed; the reason is shown with it. |
| `followup_delivered` | The follow-up has reached the running agent. |

A follow-up (a message sent while a run of the thread is active, 09 section 7) that is still
`received` shows "Waiting for the run to end" while a run is active, and one that a person's stop
discarded (`cancelled` with `user_cancelled`) shows "Discarded: the run was stopped" (addendum of
2026-11-18, FIX-followup-media-steer; components.md section 5).

### 6.4 Long replies

Messages over `ui.message_collapse_lines` lines are collapsed with "Show more";
code blocks wrap long lines by default and can be switched to a horizontal scroll, and a code
block higher than `ui.code_block_collapse_lines` lines shows collapsed with "Show all" (6.14,
addendum of 2026-10-31; this replaces the earlier rule that code blocks scroll horizontally
instead of wrapping). A table wider than the view keeps its columns, each cell on one line,
and scrolls sideways, with a visible scrollbar on the desktop (macOS, Windows) that can be
dragged, shift and the mouse wheel, a sideways trackpad gesture, and a drag on the phone
(addendum of 2026-11-04, F-AGENT-FORMAT; agents write tables as GFM tables, 09 4.11). Long
replies are never split across several
messages; one fenced code block renders as one block however long it is. A text larger than
`message.max_content_bytes` goes out as one message whose rest is one text attachment (6.13).

### 6.5 Components

Buttons apply once and only for those authorized. Whoever is not authorized sees them disabled
with a reason ("Only the triggering person or an owner"). After use, the card shows person, choice
and time. Expired components (`component.default_ttl`) show "Expired". Double clicks do not create
a second interaction.

### 6.6 Offline and queue

- Banner "Offline" at the top of the content; connecting runs in the background with backoff.
- Sent messages appear immediately with "sending" at the end of the thread.
- Permanent errors show the reason with "Send again" (new ID), "Edit", "Discard".
- If the person loses access, open views close with "No access anymore"; waiting
  messages remain as text for copying.
- After reconnecting, the app first catches up and then sends ([04](04-sync-protocol.md)
  section 13.4).
- A history that cannot be read (the chat itself or a page of earlier messages; refused or
  offline) names the reason with "Try again" instead of staying empty or loading without end,
  and reads again when the connection returns; a defect of the app is reported, not hidden
  (issue 1153).

### 6.7 Other rules

- **Not found instead of forbidden.** A link to something invisible shows "Not found or
  no access", regardless of whether it exists (B7).
- **Mention suggestions** show only people and agents that the person may see.
- **View "Mentions"** loads its first page again while it is open when a new mention arrives
  (the signal that raises the mention counter of the sidebar) and keeps the pages loaded so far;
  a mention after the read position of its chat on this device carries "Unread". A failed first
  page loads again when the connection returns (issue 785).
- **Session column** reads the agent sessions, the thread cost and the run count again on
  `agent_session.changed` and when a run of the thread ends; `/new` and `/resume` confirm what
  they sent. Earlier sessions show reference, model, cost and time span (09 9.3; the end reason
  is not shown yet, issue 775).
- **Titles:** automatically set titles carry a small "automatic" mark; editing makes the title
  manual.
- **Operator:** The channel header names the operator. Without an operator it says "No agent
  answers here"; so an agent never answers in the wrong channel unnoticed.
- **Costs:** in Organization mode with "Estimate" until reconciled; in Personal mode with
  "Information only".
- **Destructive actions** (delete a message, a space, a channel or a chat (6.18), revoke a grant,
  revoke a device) ask for confirmation once; administration actions with step-up ask for the
  confirmation of the device. "Log out" in the apps (the foot of the desktop sidebar and the
  phone's Me tab) asks once as well: it deletes the data of the device and its device keys, and
  the dialog names the number of changes that still wait to be sent and are lost.
- **Move:** The dialog shows only channels with the same operator; the thread ID stays.
- **Each device navigates on its own** (addendum of 2026-10-29, R-PR-24). What a device shows
  is its own: the route (open space, channel, thread or view), the selected sidebar row, the open
  and hidden columns, which spaces and thread groups of the sidebar are collapsed and the scroll
  position are never written to the server and never follow another device of the person. Only
  data crosses devices (04 14): messages, read state and the counters it gives, drafts, settings,
  the personal order of the sidebar (spaces, channels, forum posts; 6.16) and notification
  preferences. Expanding a space on the phone
  to open a chat leaves the space as it was on the desktop; an upgraded app keeps the collapse
  state it showed last, a new device starts with every space expanded. Opening a thread on one
  device marks it read there; the other device updates its
  counters and stays where it is. Only an action of the person on that device changes its route:
  a click in the app, a clicked notification or push, a link.

### 6.8 Threads in the sidebar

Addendum of 2026-10-27 (R-PR-17, rulings D-SB-1 to D-SB-13,
[design note](../design/sidebar-sessions.md)). Applies to the desktop sidebar (D1) and to the
spaces screen on the phone (M1).

Addendum of 2026-10-29 (R-PR-23, rulings D-M4-46-1 to D-M4-46-5): a forum lists every open post,
like Discord, ordered by last activity, with "Show more" beyond a limit (items 2 to 4); text
channels keep their rule. Reason: owner decision of 2026-10-29; after an import most open posts of
a forum had no activity within `ui.sidebar_thread_window`, so a forum with 24 open posts showed
none of them.

1. **Group.** Under each forum and each text channel the sidebar shows a group of thread rows
   (forum posts, threads from messages of the main thread), indented with a tree line. The main
   thread of a text channel is the channel row itself.
2. **Which threads.** In a forum every open post shows (every post the client holds: the active
   threads of the snapshot, 04 6.3 item 4, the open posts the client lists for each forum after a
   full snapshot, the posts that events brought and the pages of the forum overview). In a text channel a thread shows when it is open and at least one holds: it
   is selected; it has an active run; it waits for the person ("Waiting for me": a run the person
   triggered in `waiting_input`, or an unread mention of the person); it is unread; its
   `last_activity_at` lies within `ui.sidebar_thread_window`. A done thread shows only while it
   is selected.
3. **Bound.** A forum group shows the newest `ui.sidebar_forum_posts_visible` open posts and the
   selected one; when the forum has more open posts, the row "Show more" above "All posts" lists
   all of them in place and then reads "Show less". Whether a forum group shows all is kept per
   device like the collapse state (item 7). A text channel has at most
   `ui.sidebar_threads_per_channel` thread rows. When more qualify, they are chosen in this
   order: selected, waiting for the person, active run, unread mentions, unread, newest activity.
4. **Order.** In a forum by last activity (`last_activity_at`), newest first, unless the person
   arranges the forum's posts by hand (6.16); in a text channel by creation time, newest first. A row that no longer qualifies disappears, and the rows of a forum
   change their order, only while the pointer is outside the sidebar and the keyboard focus is
   not in it; until then the rows stay in place, and a post new to the group appears at the top.
   "Show more" and "Show less" apply at once. A pointer that rests on the sidebar while the person
   types outside it does not hold: a key press other than a lone modifier key, with the keyboard
   focus outside the sidebar, ends its hold until the pointer moves over the sidebar again
   (addendum of 2026-11-01, brief FIX-autoarrange-channels).
5. **"All posts".** An expanded forum group ends with the row "All posts", which opens the forum
   overview D15; it carries the unread mark and the mention counter of the posts not shown in the
   group, never a total. Text channels have no such row.
6. **Markers.** A thread row has the states of a channel row (components.md 7) and, in front of
   the title, the run state icon (running, waiting for an answer, failed) instead of the run dot. A
   title that is still empty reads "New chat" with the "automatic" mark (6.7, 09 12). The channel
   row of an expanded group counts unread and mentions only of its threads that are not shown and
   of its main thread; a collapsed group counts all; the run dot of a channel covers all its
   threads. A chat with agent news the person has not seen shows the status mark of 6.17 instead
   of the unread bar (addendum of 2026-10-31).
7. **Collapse.** Each channel with thread rows has its own arrow; groups are expanded by default.
   The collapse state of a group, whether a forum group shows all its open posts (item 3) and
   whether the forum overview is pinned as a column are kept per device in the local database and
   are not synchronized (like the Done section in 6.1).
8. **New chat.** Every forum row has the action "+" (visible on hover, on keyboard focus and on the
   selected forum; always on touch), labelled "New chat in <forum>" in a forum with a project
   binding and "New post in <forum>" otherwise; it is also in the context menu of the forum, and
   Cmd+N (Ctrl+N) starts it in the forum of the focused or selected row. It opens the new chat view
   in the content column without a dialog: the input has the focus; the title is optional when the
   forum has an operator agent (the agent names the chat, 09 12) and required otherwise; tags are
   optional. At the top of the forum's group a draft row "New chat" appears and is selected. Its
   text is the person's draft of a new post in this forum (03 `drafts` with `thread_id` NULL, one
   per person and forum), so it survives a restart and appears on the person's other devices; "+"
   on a forum that has such a draft opens it instead of a second one. Sending creates the post with
   its first message through the outbox (`thread.create`); the draft row becomes the post row in
   place. An empty draft is discarded when the person leaves the view. The composer takes files
   before the chat exists, as the composer of a chat does (addendum of 2026-11-13,
   docs/decisions.d/FEAT-NEW-CHAT-ATTACH.md): pasted, picked or dropped on the desktop, from the
   camera, the library or the files on the phone, with or without text. They wait on the device
   until the send and are uploaded with it; the first message carries them, so the agent of the
   forum gets them with the message that starts its run. A file removed before the send leaves
   nothing behind; files not sent last while the app runs.
9. **No worktree per post.** A new chat in a project forum is a new agent session in the same
   project folder; the app and the runner create no git worktree for it (09 18.1).
10. **Dragging.** Spaces, channels and forum posts are dragged within their parent into the
    person's own order, and each level can be arranged by activity instead (6.16, addendum of
    2026-10-31, replaces the former rule that channel and thread rows cannot be dragged). Threads of
    a text channel cannot be dragged. Moving a thread to another channel stays the dialog of 6.7.
11. **Kind of a channel.** The channel icon (`channel.text`, `channel.forum`, `channel.project`) has
    a tooltip and a screen reader text that explain the kind in one sentence (section 4); the
    channel header shows the same sentence as its subtitle, and an empty forum shows it as its
    empty state.

### 6.9 New project

Addendum of 2026-10-28 (R-PR-20, rulings D-M4-43-1 to D-M4-43-12,
[design note](../design/new-project.md)). Applies to the desktop sidebar (D1); the phone shows the
result like any forum.

1. **Entry.** A space row has the action "New project" (visible on hover, on keyboard focus and on
   the selected space), and the space menu has the same entry. Both show only for an owner, because
   binding a project is an owner action with step-up (05 `channel.project.bind`).
2. **Dialog.** A short dialog with four modes: "Empty project" (a new folder with `git init`),
   "Clone repository" (an `https` URL), "Existing folder" (a folder name under the runner's
   projects folder) and "Start from an idea" (a multi-line text; the project is created empty and
   the idea becomes its first chat). Fields: the name (suggested from the URL or the idea, at most
   `ui.new_project_name_max_chars` characters, editable; used for the forum and the folder), the
   runner and the mode's own field. The runner list offers the active agents that can serve a
   project (`adapter_kind` `code_runner`, [09](09-agents.md) 18.16); every other active agent is
   shown greyed out with the hint that it cannot work in a project folder (addendum of
   2026-11-04). The default is the space's default operator when it can serve a project, otherwise
   the only such agent when there is exactly one, otherwise none. The
   dialog checks the name (letters, digits, `.`, `_`, `-`, starting with a letter or digit) and the
   URL (`https` with a host) before it sends.
3. **Steps.** "Create" runs, in order: create the forum (`channel.create`), assign the runner when
   it is not the space's default operator (`channel.operator.set`), bind the project
   (`channel.project.bind` with `provision` `init`, `clone` or `none`), allow the runner to upload
   reply files in the forum (`grant.create`: `write` with `upload` for the runner on the forum,
   addendum of 2026-11-04), wait until the runner reports the project ready
   (`getChannelBehavior`, every `ui.new_project_poll_interval`), and for an idea post it
   (`thread.create`). The dialog lists the steps with the states waiting, running,
   done and failed; while the runner works the folder step reads "Creating folder" or "Cloning".
   A step-up prompt appears where an action needs one.
4. **Idea.** The idea is first stored as the person's draft of a new post in the new forum (6.8
   item 8) and sent with an empty title once the project is ready, so the agent answers in the new
   chat and names it. If the dialog closes before, the idea stays as that draft.
5. **Failure.** A failed step shows its name and one sentence for its cause: a taken name, a
   folder already bound to another forum, a refused step-up, a folder that already exists, a
   failed clone, a missing folder, a folder that is not a Git repository (only from a runner
   before the addendum of 2026-10-30, which treats Git as optional), a runner that has not
   answered. The fields of the steps not done yet stay editable (for example the URL after a
   failed clone, the folder name after a taken folder); "Try again" resumes at the failed step with
   them and creates nothing twice; "Close" keeps what exists. After "Try again" for a failed
   creation (`clone_failed`, `init_failed`, `provision_timeout`) the runner keeps the old reason
   until it tries the same binding again after `runner.provision_retry_after` (09 18.12 item 6):
   the dialog says so and reads on, and fails with the old reason only when it stays past
   `ui.new_project_wait`; any other answer counts as usual.
6. **Waiting.** When the project is not ready after `ui.new_project_wait`, the dialog says that the
   runner has not finished and that the forum becomes ready by itself; the person may close it.
7. **Done.** The dialog closes and opens the new forum, for an idea the new chat; the forum shows
   as a project in the sidebar (6.8 item 11).

8. **Project not ready** (addendum of 2026-11-04, F-PROJEKT-BEREIT). No post in a project forum
   fails silently. While the binding of a project forum is not ready, the forum header and the
   chat header show a banner "Project not ready: <cause>" with the cause from `ready_reason`
   ([09](09-agents.md) 18.12, 18.16) and, when the forum's runner is offline, that it is offline.
   The banner offers the action that fixes the cause: "Make <runner> the runner" for
   `operator_cannot_serve_project` (owner, `channel.operator.set`, offered when exactly one agent
   can serve a project), "Change folder name" for `workspace_exists` (owner,
   `channel.project.bind` with the new folder) and otherwise "Check again". The banner needs the
   binding, which only a person with `manage` may read: the app asks only for such a person, once
   for all banners of the forum on screen, and a read that fails shows "Could not check whether
   the project is ready: <reason>" with "Check again" instead of looking ready (addendum of
   2026-11-30, #1258). A message whose
   trigger icon is the red X with `project_not_ready`, `operator_cannot_serve_project` or
   `operator_not_in_channel` shows the same cause next to the icon and, for its author,
   "Trigger again" (`retriggerMessage`, [09](09-agents.md) 3.8), which sends the stored message to
   the agent once the cause is fixed. Desktop and phone show the same banner and actions.

### 6.10 Forums for existing folders

Addendum of 2026-10-29 (R-PR-21, rulings D-M4-44-1 to D-M4-44-7,
[design note](../design/new-project.md) section 6). Applies to the desktop sidebar (D1), owners
only, like 6.9.

1. **Entry.** The space menu has the entry "Add forums for existing folders" below "New project
   in".
2. **List.** The dialog has the runner field of 6.9 (the active agents, default the space's
   default operator) and lists the folders that this runner reported under its projects folder
   and that no forum is bound to (`listAgentProjectFolders`, [09-agents.md](09-agents.md) 18.13),
   in name order, each with a checkbox, all checked. A changed runner loads its list again. An
   empty list says that every folder already has a forum; a runner that never reported its
   folders is named so (an older runner or one not connected yet). Nothing is created before the
   person presses "Add forums"; the list is the preview of what will be created.
3. **Steps.** For each checked folder in list order: create a forum named like the folder
   (`channel.create`), assign the runner when it is not the space's default operator
   (`channel.operator.set`), bind the folder (`channel.project.bind` with `provision` `none` and
   the folder name as `workspace_ref`). Then the dialog reads the readiness of all bound forums
   every `ui.new_project_poll_interval` until each is ready or names a reason. Every row shows its
   state (waiting, running, done, failed) and, on a failure, the sentence of 6.9 item 5; the other
   folders go on. A step-up prompt appears once, where the first action needs it.
4. **Resume.** "Try again" runs the failed rows again from their failed step with the forum they
   already have, so no folder gets a second forum; "Close" keeps what exists. A folder that got a
   forum since the list was loaded fails with "already bound" and its new forum stays a plain
   forum, as in 6.9.
5. **Waiting.** Rows not ready after `ui.new_project_wait` say that the runner has not finished;
   the person may close the dialog and the forums become ready by themselves.

### 6.11 Rename project

Addendum of 2026-10-29 (R-PR-21, D-M4-44-6, D-M4-44-7). The menu of a forum with a project binding
(`Channel.project_bound`) has "Rename project" for a person with `manage` on the forum
(`channel.update`). It opens a short dialog with the current name; "Rename" changes the forum's
name (`updateChannel` with the forum's version as `If-Match`). The folder, the binding and the
sessions stay as they are. The name is trimmed and not empty; the server checks its length
(`channel.name_max_chars`, 03) and a refusal shows its sentence in the dialog, and a changed version
(`version_conflict`) reads the forum again and asks the person to confirm the new name once more.

### 6.12 Copying blocks of a message

Addendum of 2026-10-29 (R-PR-25, rulings D-M4-48-1 to D-M4-48-7). Reason: owner request of
2026-10-29; in Discord a tap on a code block on the phone never copied it and "Copy text" always
copied the whole message, so a command or a quoted passage had to be cut out of it by hand.
Applies to every message the renderer draws, on the desktop (macOS, Windows) and on the phone
(iOS, Android).

1. **Desktop.** Every code block (fenced or indented) and every quote block has a small copy
   button at its top right ("Copy code", "Copy quote"); it copies exactly that block and confirms
   with "Copied". It is a button for the keyboard and the screen reader, and its label is never
   part of a text selection. A click on the text of a block copies nothing.
2. **Phone.** A tap on a code block or a quote block copies exactly that block, with a short
   "Copied" and a light haptic; the block has no button. A long press on the message opens the
   message menu (the menu of a right click on the desktop), where "Copy text" copies the whole
   message. A tap on a link inside a
   block opens the link, a horizontal drag scrolls a code block; neither copies. A screen reader
   copies a block through its action "Copy code" or "Copy quote".
3. **Code block.** The copy is the raw content between the fences, byte for byte: indentation,
   tabs, trailing spaces, blank lines, every Unicode character and long lines stay as they are;
   the fence lines and the language tag are not part of it, and nothing of the rendering (soft
   wraps, horizontal scroll) is. Line breaks are LF. Trailing line break rule: only the line break
   that ends the last content line is dropped, so a one-line block copies without a line break
   and a block that ends in blank lines keeps them; an unclosed fence copies to the end of the
   message. An indented fence removes only its own indentation (CommonMark).
4. **Quote block.** The copy is the quote without its `>` markers. As plain text it keeps the
   line breaks of the source and gives inline Markdown as its text (emphasis, inline code and
   links as their text, an image as its alt text); blocks are separated by an empty line, a list
   item starts with "- " or its number, a task with "[x] " or "[ ] ", a code block keeps its raw
   content and a table row is its cells separated by a tab. Where the platform clipboard holds
   rich text (all four apps: the HTML flavor of the pasteboard on macOS and iOS, "HTML Format"
   on Windows, an HTML clip on Android) the same copy also carries an HTML form, so a paste into
   a rich editor keeps emphasis, code, lists, tables and the `https`, `http` and `mailto` links;
   any other link and every image are text only, so a paste loads nothing. If the rich form
   cannot be written, the plain text still is.
5. **Nesting.** A block inside another copies only itself: the code block or quote inside a
   quote copies its own content, the outer quote copies all of its content as text.
6. **Selection.** Selecting part of a message with the system selection (6.15 on the desktop, the
   view "Select text" on the phone) is not changed by the copy targets: a tap is the block's, a
   long press and a drag stay with the selection and the message.
7. **Copy as text** (addendum of 2026-11-04, R-PR-35, ticket F-KOPIER-FLIESSTEXT). Agents hand a
   text to forward (a reply to a colleague, a mail) in a fenced block so it can be copied, and
   often break its lines by hand after 60 to 70 characters; "Copy code" copied those breaks, so a
   paste into a mail or another chat arrived as a packet of short lines, and "Wrap lines" changed
   nothing about it. A code block without a language or with the language `text`, `plaintext`,
   `txt`, `markdown` or `md` (in any case) therefore has a second button "Copy as text" in its
   header, on the desktop left of "Copy code" and on the phone beside the toggle of 6.14; a tap on
   it never triggers the copy of the whole block. It copies the block as running text, plain text
   only: the line breaks inside a paragraph become one space (white space at the join collapses
   to that space), and a blank line (also one of only white space) stays the break between two
   paragraphs, several blank lines become one; a line that starts a list item (`-`, `*`, `+`, a
   number with `.` or `)`, each followed by a space or the line end) or a heading (`#`) stays its
   own line, and a following line without such a start joins its item; a line that ends in a
   Markdown hard break (two spaces or a backslash that is not itself escaped) and is followed by
   another line of its paragraph keeps its line break without the marker. CRLF and a lone CR count
   as line breaks; leading and trailing blank lines and the trailing line break are
   dropped. Every other character stays as it is, Unicode included (emoji, umlauts, dashes,
   quotes). A block in any other language never offers it, so code is never changed, and
   "Copy code" stays the exact copy of item 3 for every block. On the desktop the button has the
   tooltip "Joins the lines of each paragraph, for a mail or a message", which the screen reader
   reads as its hint.

### 6.13 Long texts

Addendum of 2026-10-29 (R-PR-26, rulings D-M4-47-1 to D-M4-47-6). Reason: owner decision of
2026-10-29; a person must never hit a length limit, unlike the 2000 characters of the former chat
tool that forced splitting a text or a paid plan.

1. **Long paste.** In the composer of a thread and of a new post (desktop and phone), a paste of
   more than `ui.composer_paste_file_chars` characters or more than `ui.composer_paste_file_lines`
   lines does not go into the field: it becomes the attachment `paste.txt`, shown as a file chip
   above the field. A paste that is exactly one fenced code block with a known language becomes
   `paste.<extension>` with the code of the block (for example `paste.py`); text that is clearly a
   file (a script with `#!`, JSON, XML, HTML, a diff) gets that extension. The chip has "Insert as
   text", which removes the file and puts the pasted text into the field at the cursor. Typed
   text, templates and quotes never become a file. A paste the attachment rules refuse (count,
   size) stays text and the refusal shows its reason. Text that an input source outside the app
   puts into the field (a dictation app or its keyboard extension, the system dictation or voice
   typing, a paste of the system menu or of an input method, the paste key of a hardware
   keyboard) counts as typed or pasted by what it inserts at once: it shows at once, enables
   send and is saved as the draft; inserted at once over either bound it becomes `paste.txt`,
   while a dictation that grows in small steps stays text as typing does (DICTATION-MOBILE).
2. **Text over the limit.** While the text of the composer is larger than
   `message.max_content_bytes` (UTF-8 bytes), a note above the field says that the rest goes out
   as `message.txt` with this message. Sending never fails with a length error: the message
   carries the head (cut at a line break, never inside a character, never inside a fenced code
   block, which moves whole into the rest) and the rest as the one attachment `message.txt` of the
   same message; head and attachment together are the text. A message is never split into
   several. Only when that attachment is refused (the count of attachments is full) the composer
   shows the limit as before and keeps the text.
3. **Agents.** The SDKs (Python `bothy_sdk.long_answers`, TypeScript `sendLongMessage`), the
   Hermes adapter and the Claude Code runner send a long answer the same way: one message, the
   rest above the limit as one attachment `answer.txt`; they never split an answer into several
   messages. When the attachment cannot be made, the head goes out with a short note, still one
   message ([09-agents.md](09-agents.md) 17.3, 18.10).
4. **Edits.** Editing a message keeps the limit of `message.max_content_bytes`: an edit carries no
   attachments ([06-api.md](06-api.md) `MessageUpdate`).

### 6.14 Readable code blocks

Addendum of 2026-10-31 (R-PR-28, rulings D-M4-49-1 to D-M4-49-6). Reason: owner decision of
2026-10-31, which overrides the former rule of 6.4 that code blocks scroll horizontally instead of
wrapping. An agent sent a long German sentence as a fenced block "to copy"; the macOS app showed it
as one cut-off line that could not be scrolled sideways (no visible scrollbar, the trackpad did not
move it) and could not be expanded, so the owner could not read what he would copy. Applies to
every code block the renderer draws, on the desktop (macOS, Windows) and on the phone (iOS,
Android).

1. **Wrap by default.** A code block (fenced or indented) wraps its long lines, so its whole
   content is visible without scrolling. A small toggle "Wrap display" in the header of every
   block, beside the copy buttons on the desktop, switches to no wrap: every line stays one line and the
   block scrolls horizontally, with a visible scrollbar on the desktop that can be dragged, shift
   and the mouse wheel, a sideways trackpad gesture, and a drag on the phone. The choice is kept per
   device and applies to every code block of that device (local view state, never synchronized);
   without a local database (before the sign-in) the toggle switches only its own block. A tap on
   the toggle on the phone never copies the block (6.12 item 2). The toggle was called "Wrap
   lines" until 2026-11-04: on a text an agent had broken by hand it changed nothing visible and
   read as broken, because it changes only the display and never the copy (item 4). Its tooltip
   on the desktop, also the screen reader's hint, says so: "Changes only the display; the copy
   keeps the line breaks of the text". Running text comes from "Copy as text" (6.12 item 7).
2. **Long blocks.** A code block higher than `ui.code_block_collapse_lines` lines of code (the
   rendered height, so wrapped lines count) shows collapsed to that height with a fade at its
   bottom and a control "Show all" below it, which expands the block in place;
   "Show less" collapses it again. The control is a button for the keyboard and the
   screen reader with its expanded state. The state lasts while the block is on screen.
3. **Indentation.** A wrapped line that starts with spaces or tabs keeps that indentation on every
   wrapped line (hanging indent), up to 16 columns, so indented code stays readable. Code blocks
   have no line numbers.
4. **Display only.** Wrapping, the horizontal scroll and the collapse change only the display: the
   copy of a block is its raw content as 6.12 item 3 defines, also while it is collapsed, and a
   system selection over a wrapped block keeps its line breaks and indentation (6.12 item 6).
5. **Syntax colors** (addendum of 2026-11-02, ticket FEAT-markdown-viewer). A block whose fence
   names a known language (the C family, Dart, JavaScript and TypeScript, Go, Rust, Swift,
   Kotlin, Java, Python, Ruby, shell, SQL, JSON, YAML) colors keywords, strings, numbers,
   comments and type names, and a `diff` block its added and removed lines, in the design
   tokens of both themes; a block without a known language stays one color. The colors are
   display only, like item 4.

### 6.15 Text selection in the history

Addendum of 2026-10-31 (R-PR-29, rulings D-M4-50-1 to D-M4-50-6). Reason: owner report of
2026-10-31 (macOS app): text in the history could be neither clicked nor dragged to select, also
not inside code blocks, so parts of messages, logs and code could not be copied; only "Copy code"
(a whole block) and "Copy text" (a whole message) worked. The cause: nothing above the messages
offered a system selection, so the text of a message was never selectable. Applies to the content
of every message of the history (main history and threads).

1. **Desktop (macOS, Windows).** The content of a message is selectable with the mouse: a click
   and a drag select across its paragraphs, lists, quotes, tables and code blocks; a double click
   selects a word, a triple click a paragraph or a line of code, and shift with a click extends
   the selection. The selection spans messages (addendum of 2026-11-02, ticket
   FIX-drag-select-autoscroll): a drag continues into the messages above and below, and while
   the pointer is held beyond the top or bottom edge of the history, the history scrolls
   continuously, faster the farther the pointer is out, and the selection grows over the
   messages that come into view; shift with a click extends a selection to a message reached
   with the scroll wheel. Every message the selection spans stays part of it while it lasts,
   also when it scrolled far out of view, and the copy is the whole range in order, one message
   apart from the next by an empty line. A code block without wrap scrolls sideways the same way
   while the pointer is held beyond its side. Only the content is selectable:
   the author's name, the time, the reply line, "(edited)", "Show more", the reactions, the files,
   the hover bar, the language label and the controls of a code block ("Copy code", "Copy as
   text", "Wrap display", "Show all") never are. The text of a card's components (6.5) and of a message still in
   the outbox is not selectable; "Copy text" copies it.
2. **Copy.** Cmd+C (Ctrl+C) copies the selection, and while text is selected the message menu of
   a right click starts with "Copy", which copies it and confirms with "Copied". On macOS a right
   click on a word outside the selection first selects that word, as the system does; on Windows
   a right click outside the selection clears it. The selection draws no menu of its own: the
   message menu is the one menu of a right click.
3. **Plain text.** A copied selection is plain text in the structure the person sees: blocks
   apart by an empty line, list items on their own lines with "- " or their number when the
   marker is selected, a table row as its cells apart by a tab, inline Markdown as its text and a
   link as its text. A part of a code block copies exactly the selected characters of its raw
   content (6.12 item 3): its line breaks, indentation, tabs and empty lines, never a fence, the
   language label or a line break of the display wrap (6.14).
4. **Actions stay.** A click or a drag that selects triggers no action of the message: no menu,
   no reply, no mark unread. A click on a link opens it; the copy buttons, "Wrap display",
   "Show all" and "Show more" work as before. A click in another message ends the selection.
5. **Phone (iOS, Android).** The history keeps its gestures: a tap on a block copies it, a long
   press opens the message menu (6.12 item 2). The menu has "Select text" after "Copy text"; it
   opens the message in a sheet with the system selection (handles, the system menu with Copy and
   Select all), whose copy follows item 3. A link in the sheet opens and closes the sheet.

### 6.16 Sidebar ordering

Addendum of 2026-10-31 (R-PR-30, rulings D-M4-51-1 to D-M4-51-9,
[design note](../design/sidebar-ordering.md)). Reason: owner request of 2026-10-31; nothing in the
sidebar could be put into an order of one's own, neither the spaces (for example five imported
spaces), nor the channels and forums of a space (a dev space with 25 project forums), nor the chats
of a forum. Applies to the desktop sidebar (D1) and to M1 on the phone. Replaces 6.8 item 10 for
channels and forum posts.

1. **Three levels.** The spaces, the channels and forums of one space, and the open posts of one
   forum each have an order. Each level is either in the person's manual order or arranged by
   activity. Threads of a text channel keep 6.8 items 2 to 4.
2. **Manual order.** The person drags a row to a new place among its siblings: on macOS and Windows
   with the mouse, a line between two rows shows where it lands; on iOS and Android a long press
   lifts the row, which then follows the finger, while a short touch opens it and a swipe scrolls.
   A row stays in its parent: a channel in its space, a post in its forum (moving a post to
   another forum stays the dialog of 6.7). The menu of a space, a channel and a forum post in the
   sidebar (right click, the menu key, Shift+F10) has "Move up" and "Move down", disabled at the
   ends, and screen readers have the same two actions on the row.
3. **Personal and kept.** The manual order of every level is the person's own and follows the
   person to every device (04 14): the spaces by `user_space_states.sort_key`, the channels of a
   space by `user_space_states.channel_order`, the posts of a forum by
   `user_channel_states.thread_order` (03). It never changes the order anyone else sees. Rows that
   are not in the person's list (a forum created later, a new post) come first, in the default
   order of the level: channels in the global order, posts by last activity, newest first. The
   collapse state of a space stays per device (6.7).
4. **Arranged by activity.** The settings `sidebar.auto_arrange_spaces` ("Arrange spaces
   automatically", default off), `sidebar.auto_arrange_channels` ("Arrange channels and projects
   automatically", default off) and `sidebar.auto_arrange_chats` ("Arrange chats automatically",
   default on) in Settings, Appearance (section 11) arrange their level by the last activity, newest
   first: a post by its `last_activity_at` (a message, a run step), a channel by the newest activity
   of its threads the device holds (its main history included), else its creation time, a space by
   the newest activity of its channels. Ties keep the manual order. Writing a message in a chat
   therefore moves the chat to the top of its forum and the forum to the top of its space when
   those levels are arranged by activity. As in 6.8 item 4 the rows of an automatic level keep
   their order while the pointer or the keyboard focus is in the sidebar (on a touch screen: a
   finger, a scroll or the screen reader) and change it once the person has left; a resting
   pointer stops holding at the first key press outside the sidebar (6.8 item 4), so a message
   written with the pointer left on the sidebar moves its forum up at once.
5. **Switched off dragging.** At a level arranged by activity a row does not lift; a note says that
   the level is arranged by activity and names the switch to turn off. "Move up" and "Move down"
   in its menu are disabled below the entry "Arranged by activity".
6. **Show more.** A forum in manual order shows the first `ui.sidebar_forum_posts_visible` posts of
   that order (6.8 item 3); a move keeps the place of the posts behind "Show more".

### 6.17 Status dots for unseen agent news

Addendum of 2026-10-31 (R-PR-31, rulings D-M4-52-1 to D-M4-52-9). Reason: owner request and
amendment of 2026-10-31; with many agent chats the person could not tell where an agent had
finished, failed or asked something without opening each chat; the idea comes from the tab dots of
a terminal app. Applies to the desktop sidebar (D1) and to M1 on the phone, on macOS, Windows, iOS
and Android.

1. **States.** The newest run of a chat (by `queued_at`) gives its status: working (`queued`,
   `running`; yellow, a ring), waiting for the person (`waiting_input`: an open question, an
   approval card, an input request; blue, a diamond), done (`completed`; green, a dot) and failed
   (`failed`; red, a triangle). A cancelled run gives none. Colours are the `on-sidebar` steps of
   the categories moss, gorse, loch and rowan ([components.md](../design/components.md) 7); the
   shapes differ, so no state rests on colour (section 8 "Color").
2. **Only unseen news.** A chat row shows the mark of its status only when the status changed
   since the person last had the chat open. Opening the chat (its history shows on the desktop or
   the phone) clears the mark, whatever its colour; the open chat never shows one. The mark comes
   back only with the next change: the run the person started finishes while they are elsewhere
   (green), the agent asks something (blue), an error (red), a new run starts (yellow).
3. **Seen follows the person.** A status counts as seen when (a) the chat is open on this device,
   (b) this device's seen mark names the same run and status (kept per device in
   `thread_seen_states`, [15](15-client-architecture.md) 6.1, never synchronized), (c) the
   person's read state of the chat was written at or after the change, on any device
   (`read_states.updated_at`; the change time is `queued_at` for working and `finished_at` for
   done and failed), or (d) for working, waiting and done, when no time can be compared, the chat
   has nothing unread and no unread mention, because these changes come with a message the person
   has then read ([09](09-agents.md) 5: the live box anchor, the question card, the answer before
   `run.finish`). A failure can come without a message and needs (a) to (c).
4. **One marker.** On a row with a status mark the unread bar does not show; the title stays bold
   while unread and the mention counter stays. Chats without agent runs keep the unread bar.
5. **Words.** The mark has a tooltip and the row label ends with the same words: "New: run
   finished", "New: agent is working", "New: waiting for you", "New: run failed". The mark stands at
   `size.status-dot` at the trailing edge of the row, before the mention counter.
6. **Projects.** A forum or channel row shows the most urgent unseen status of its chats, its
   main history included (red over blue over yellow over green), while the personal setting
   `sidebar.show_project_status` ("Show status on projects", default on, section 11) is on; off, a
   text channel row shows only the status of its main history, which is its own chat. Space rows
   show no status.

### 6.18 Deleting

Addendum of 2026-11-01 (R-PR-33, rulings D-DEL-1 to D-DEL-16,
[design note](../design/delete.md)). Reason: owner request of 2026-11-01; nothing could be deleted
in the app, neither a space, a channel, a project nor a chat. Applies to macOS, Windows, iOS and
Android; the server side is in 05 (`space.delete`, `channel.delete`, `thread.delete` and their
restores), 07 4.5a and 20 4.2a.

1. **Entries.** "Delete space..." in the space menu of the sidebar; "Delete channel..." in the
   menu of a channel or forum in the sidebar and of the "More" button of its main history;
   "Delete project..." in the same menus of a forum with a project binding; "Delete chat..." in
   the menu of a chat row in the sidebar, of a row of the post list and of the "More" button of a
   chat's history. The entry stands at the end of its menu after a divider. On the phone the same
   menus open with a long press on the row, and the overflow menu of the header is the "More"
   button. The web console has no spaces, channels or chats and no entry (D-DEL-14).
2. **Who sees them.** A space: its owner. A channel or a forum: whoever has `manage` on it. A
   chat: its creator or whoever has `manage` on its channel, never for a main thread and never in
   an archived or read only channel. Without the right the entry does not show.
3. **Confirmation.** A dialog with the title "Delete <name>?" reads `getSpaceDeletion`,
   `getChannelDeletion` or `getThreadDeletion` when it opens and says in one sentence what goes,
   naming only the counts that are not zero: channels, chats, messages, files and agent sessions
   ("This deletes 2 chats, 140 messages, 3 files and 2 agent sessions."); with every count zero it
   says that the item is empty. While the counts load it shows a loading state; a failed read
   shows an error sentence with "Try again". A hint says that the deletion can be undone for a
   short time. The buttons are "Cancel" and "Delete" in the destructive style; "Delete" is enabled
   once the counts show.
4. **Project folder.** For an owner the dialog of a forum with a project binding has the box
   "Also move the project folder <name> to the trash", unchecked by default (`trash_project_folder`
   of `deleteChannel`; the runner moves it to the trash of its host once the deletion is final,
   never removes it, [09](09-agents.md) 18.15). The box is disabled with one sentence when the
   runner has not checked the folder yet ("The runner has not checked the folder yet.") or its
   check refused it, one sentence per reason code:

   | Reason code | Sentence |
   |---|---|
   | `outside_root` | The folder is outside the runner's projects folder. |
   | `symlink` | The folder is a link to another place. |
   | `foreign_worktree` | The folder is a Git work tree of another repository. |
   | `uncommitted_changes` | The folder has changes that are not committed. |
   | `unpushed_commits` | The folder has commits that are not pushed. |
   | `contains_other_project` | The folder contains another project. |
   | `workspace_missing` | The folder does not exist on the runner's host. |
   | `check_failed` | The runner could not check the folder. |
   | any other code | The runner does not move this folder. |

5. **Step-up.** Deleting and restoring a space or a channel asks for the step-up of the device
   (05 4.5); deleting and restoring a chat does not.
6. **Undo.** After the delete the item leaves the sidebar at once, and a toast "Deleted <name>"
   with "Undo" shows until `undo_until` of the answer minus 2 seconds (`ui.delete_undo_toast`
   only when the answer has no `undo_until`), so the undo stays as long as the server allows it
   (WCAG 2.2.1). While it shows, Cmd+Z on macOS and Ctrl+Z on Windows do the same as "Undo",
   unless the focus is in a text field or a terminal, and on a desktop the toast names that key
   (addendum of 2026-11-30, #694). "Undo" calls `restoreSpace`, `restoreChannel` or `restoreThread`; when
   the server answers that the window has passed (`409 conflict`, `undo_window_passed`), the toast
   says in one sentence that the deletion can no longer be undone.
7. **Folder outcome.** When the box was checked, the client reads `getChannelDeletion` every 2
   seconds after `undo_until`, for at most `ui.delete_folder_wait`, and shows the outcome once:
   "Moved the folder <name> to the trash." or "Kept the folder <name>: <reason>", the reason
   being the sentence of item 4. Without an outcome in that time it shows nothing.
8. **Every client.** A `space.archived` or `channel.archived` whose object carries `deleted_at`,
   and a `thread.updated` with `deleted_at`, remove the item and its local content as a removed
   target ([04](04-sync-protocol.md) 8.3): the sidebar drops it at once and its open views close
   with "This chat was deleted." instead of "No access anymore" (waiting messages stay as text, as
   in 6.6), on every device of every reader. A later version without `deleted_at` brings it back into the
   sidebar and its history loads again from the server. The person's order of 6.16 stays, so a
   restored item returns to its place.
9. **No separate new chat entry.** No code builds a sidebar entry with the channel sign that starts
   a new chat; "+" of a forum row, "New chat in <forum>" of the forum menu and Cmd+N (Ctrl+N) start
   a chat (6.8 item 8). Such an entry is a text channel in the instance's data and goes with this
   delete (D-DEL-16).

### 6.19 Document viewer of attachments

Addendum of 2026-11-02 (R-PR-34, rulings D-FEAT-MDV-1 to D-FEAT-MDV-8 in
[docs/decisions.d/FEAT-markdown-viewer.md](../decisions.d/FEAT-markdown-viewer.md)). Reason:
owner request of 2026-11-02: most of what agents send are Markdown files, and a `.md`
attachment (also an `answer.txt` of a long answer, 6.13) could only be saved or opened in
another app. Applies to the desktop (macOS, Windows) and the phone (iOS, Android); the admin
console shows no attachments.

1. **What opens.** A servable attachment (12 2 "ready") named `.md`, `.markdown`, `.txt`,
   `.log`, `.json`, `.yaml`, `.yml` or `.csv`, or of the MIME type `text/markdown`,
   `text/plain`, `application/json`, `text/csv` or a YAML type, opens in the document viewer on
   a tap or click of its tile and on "Open". A file being checked, blocked, failed or deleted
   never opens (`scan_status` is respected). "Open" on a servable image shows the image viewer,
   the same one as a tap on its preview, on the desktop and the phone. "Open" on every other file
   leaves the app: the default app of the system on the desktop, the share sheet of the system on
   the phone, where the person chooses; a phone never hands a file to an app the person did not
   choose. The image viewer offers "Save as" and, on the phone, "Share" (the same share sheet), on
   the desktop "Open in another app" (docs/decisions.d/FIX-PHONE-SAVE-AS.md).
2. **Rendering.** Markdown renders with the renderer of messages (one renderer, 6.12, 6.14):
   headings, nested lists, task lists, tables with a horizontal scroll, code blocks with syntax
   colors and the copy, wrap and collapse of 6.14, inline code, quotes, links and horizontal
   rules; raw HTML shows as text. JSON shows pretty-printed, a CSV of at most 500 rows and 40
   columns as a table, YAML, text and logs as monospaced text. The text keeps a readable line
   length on a wide screen (`layout.message-max-width`), in light and dark.
3. **Links and images.** A web link opens in the browser and an internal path in the app, after
   the viewer closes; a relative link that names another attachment of the same message opens
   that file (a text file in a second viewer above, an image in the image viewer, any other as
   "Open" does); a link to
   `#heading` jumps to that heading. An image that names another image attachment of the message
   (by its file name or `attachment:<id>`) shows its thumbnail from the server; an image from the
   web shows a button "Load image from <domain>" and loads only on that click.
4. **Toolbar.** "Contents" (with two headings or more), "Raw text" / "Formatted" (where a
   formatted form exists), "Search", "Copy all" (the whole text), "Save as" and "Open in another
   app". Search (Cmd+F, Ctrl+F) marks every match, the current one stronger, shows "n of m",
   steps with Enter, Shift+Enter and the buttons, scrolls the current match into view and
   expands a collapsed code block that holds it; Esc closes the search, a second Esc the viewer.
5. **Contents.** The headings of the document as a list indented by level: a side panel on a
   wide screen (shown by default from three headings, hidden and shown with "Contents"), a sheet
   on a narrow screen; a heading jumps to its place.
6. **Reading.** Text is selectable: on the desktop with the mouse selection of 6.15, which
   scrolls while a drag is held beyond the edge; on the phone with the system selection.
   Arrow keys, Space and Shift+Space, Page up and down, Home and End scroll. The viewer is a
   large dialog on the desktop and full screen on the phone.
7. **Large files.** The viewer reads at most 8 MB of a file and says so when it shows only the
   beginning. A file above 1 MB opens as raw text with a notice and "Show formatted"; both forms
   build lazily, block by block, so a long file opens without freezing.

### 6.20 New agent

Addendum of 2026-11-06 (stage A1, R-PR-36, [26-builtin-agents.md](26-builtin-agents.md) 8,
[design note](../design/builtin-agents.md)). Applies to the desktop, the phone and the web
console.

1. **Entry.** The agent list of the administration and the space menu have "New agent", shown
   only to owners and only when at least one runner reports that it hosts agents (26 8.1); on an
   older server the entry is missing.
2. **Start.** Three ways: "From a template" (the list of 26 7 with name, description and the
   secrets each needs), "Interview" (the builder asks one or two questions at a time; the person
   answers in their own words; "Use what we have" asks for the draft early) and "Empty form". Without
   a builder, or when it does not answer, the interview says why and offers the other two. An
   interview that reaches the server's limit of turns ends with the draft
   ([26-builtin-agents.md](26-builtin-agents.md) 6.1 item 1), never with an error.
3. **Preview.** One editable page with everything that will be created: name, handle,
   description, instructions, each skill, each MCP server with the secret names to add on
   the runner host, the hosting runner, the tool class with what it does and does not load, the
   billing mode, the model and the cost cap per run, and the channel to create (space and name) or
   none. The cost estimate of the interview so far is shown.
4. **Steps.** "Create" runs the steps of 26 8.2 in their order (create the agent, set a class
   above `chat`, store the definition, billing, channel and operator) with the states waiting,
   running, done and failed, and a step-up prompt where one is needed. The class comes before the
   definition, so a definition with a local (`stdio`) MCP server is accepted. A failed step shows
   one sentence for its cause and the editable preview; "Try again" runs the steps not done yet in
   that order, a lowered class after the definition, and creates nothing twice; "Close" keeps what
   exists (26 8.3).
5. **Done.** The dialog opens the new channel, or the agent card when no channel was created.
6. **Edit.** The agent card of a built-in agent offers "Edit" (the same preview, saved as a new
   version with step-up; a raised class is set before saving, a lowered one after it, 26 8.4),
   "Versions" (undo by saving an older version again, with the same class order), "Change runner"
   and "Disable". An agent without a definition shows "Not set up" with "Continue setup".

### 6.21 Autonomous runs in a thread

Addendum of 2026-11-06 (stage AR, R-PR-37, [09-agents.md](09-agents.md) 5.8 and 18.19). Applies to
the desktop and the phone on a server of stage AR, not to the web console, which has no chats
(5.5). The wake-up parts apply only for an agent that reports `wakes`, except that pending
wake-ups and their cancel button stay visible when it no longer does (a runner that turned
`runner.wakes` off, 16 10.1); the end-state display also applies when the agent does not report
`wakes`, and so do the notes of item 3, which stay visible whatever the agent reports now: the
`system` messages are messages of the thread, and the "Ended waiting" note and the usage-limit
notice are derived from the stored run and its wake-ups, not stored as messages (issue 567).

Build state: the server (AR-04) and the views below on the desktop and the phone (AR-08) are
built; the runner side is not built yet (AR-05 to AR-07, 09 5.8). No runner reports `wakes` and
no runner reports an end state, so no wake-up, wake run, recovery run, end state or usage-limit
notice appears today, and the channel switch of item 5 can be set but has no effect until a
runner of AR-05 serves the channel.

1. **Pending wake-ups.** A thread with pending wake-ups shows them above the composer: the label,
   the condition ("in 20 minutes", "at 17:55", "when the checks of #123 finish", "when the command
   succeeds"), the time it fires at the earliest, the deadline and a cancel button for the
   wake-up's person, the agent's owner and a person with `manage` on the channel.
2. **End of a run.** The collapsed line of a finished run shows its end state ("Done", "Waiting",
   "Needs you") and, when a wake-up is pending, when the thread continues. A finished run without
   `end_state` (an older run, a runner with `runner.end_state` off, another runtime; 09 18.19.11)
   shows no end state and no "Ended waiting" note: its line stays as it was before stage AR (issue
   567).
3. **Notes.** The `system` messages of 09 5.8.4 (refused, expired, failed, cancelled), the note
   "Ended waiting, but nothing will wake this thread" (09 18.19.11), the chain and idle cap notes
   with "Reply to continue" (09 5.8.6), and the usage-limit notice "Usage limit of the account
   reached; continues at <time>" or, without permission, "Reply after <time> to continue" (09
   18.19.10) are shown as notes of the thread, never as messages of a person.
4. **Wake runs.** A run started by a wake-up shows "Woke up: <label>" instead of a triggering
   message; a recovery run shows "Continued after lost work".
5. **Channel switch.** The channel menu has the entry "Let agents continue on their own"
   (`allow_autonomous_runs`), shown to persons with `manage`; it opens the switch with the
   sentence that owners always may and that every other person's wake-ups need this switch. The
   apps have no channel settings view (3.2, D-AR-08-9), so the menu is where the switch lives.

### 6.22 Archiving a channel or project for oneself

Addendum of 2026-11-08 (R-PR-38, rulings in docs/decisions.d/PROJ-ARCHIVE.md). Reason: owner request
of 2026-11-08; finished projects pile up in a space and should leave the list like done threads,
without deleting anything. Applies to the desktop sidebar (D1) and to the phone sidebar (M1). Not
the same as archiving a channel for everyone (`channel.archive`, 05), which makes it final and read
only.

1. **Entry.** The sidebar menu of a channel or forum (right click, the menu key and Shift+F10 on
   macOS and Windows, a long press on iOS and Android) has "Archive project" for a forum with a
   project binding and "Archive" for every other channel or forum, above the delete entry. Direct
   messages have no such entry. Screen readers have the same action on the row.
2. **Where it goes.** An archived channel leaves the normal list of its space and shows in a section
   "Archived (n)" at the very bottom of its space group, below every other channel; n counts the
   archived channels of the space. The section is collapsed by default; whether it is collapsed is
   kept per device, like the Done section of a forum (6.1). The section is hidden while the space
   has no archived channel.
3. **Restore.** The menu of a row in the section has "Restore" instead of "Archive" (screen readers
   too). The channel goes back to its earlier place: archiving does not change the person's manual
   order of the space (6.16 item 3), so the row returns where it was.
4. **Nothing else changes.** Archiving is personal (per person and channel) and follows the person
   to every device (04 14, `user_channel_states.hidden_at` in 03). Nothing is deleted or made read
   only, no right changes, nobody else sees a difference, runs keep going, and an archived channel
   opens from its row in the section, a link, a search hit or a notification as before.
   Notifications, unread counts and mentions of an archived channel still reach the person: its
   row in the section shows them, the collapsed row "Archived (n)" carries the unread mark and the
   mentions of the channels it does not show (as "All posts" does, 6.8 item 5), and the space
   shows its unread dot.
5. **Automatic arrangement.** A channel arranged by activity (6.16 item 4) stays in the section while
   archived; activity does not bring it back.

### 6.23 Team channels

Addendum of 2026-11-21 (FEAT-TEAM-CHANNEL-APP; server contract [09-agents.md](09-agents.md) 3.9,
design [cross-project-handoff.md](../design/cross-project-handoff.md) MVP items 2 and 6; rulings in
docs/decisions.d/FEAT-TEAM-CHANNEL-APP.md). Applies to the desktop and the phone, for owners only:
only owners read a team channel (09 3.9.1), and a person who is no owner sees none of this.

1. **Switch and members.** The menu of a text channel that is neither archived nor read-only has
   "Team channel..." for an owner. Its dialog has the switch "Team mode" (`enableChannelTeam`,
   `disableChannelTeam`) with a sentence on what it does; while it is on, the members with handle,
   agent and home channel, a remove button per member (`removeTeamMember`), a form to add a member
   (agent, home channel and handle, `addTeamMember`) and "Stop all" (`stopChannelTeam`). The agent
   choice lists the active agents of the server (`listAgents`) and filters them from the first
   typed letter; an agent whose every home channel is already a member is not offered. The home
   channel choice lists the channels the chosen agent operates (not a direct message, not archived,
   not read-only, not the team channel) in which it is no member yet; with exactly one it is chosen
   at once. The handle is filled in from the chosen home channel's name (lower case, reduced to the
   pattern of 09 3.9.1, made unique among the members with `-2`, `-3`, the agent's handle when the
   name leaves nothing) and stays editable; a handle the owner typed is never replaced. A handle
   that does not match the pattern of 09 3.9.1 cannot be sent. A refusal stays in the dialog with
   the server's reason.
2. **Member bar.** Under the thread header of every thread of a team channel a bar shows each
   member as `@handle` with its state: "working" while the member's agent has an active run in its
   work thread, "paused" while member mentions of the channel are paused and the member does not
   work, else "idle". While the channel is paused a line names the reason and says that a message
   goes on. "Stop all" is enabled while a member works; the settings button opens the dialog of
   item 1. Screen readers read each member as "@handle, state".
3. **Messages.** A text reply of a member's agent in the team channel (a mirror, 09 3.9.4) shows
   the member it came from as its author (`team_handle`, 09 3.9.2; FIX-TEAM-MEMBER-ATTRIBUTION;
   owner word of 2026-11-22, FIX-TEAM-MEMBER-AUTHOR-DISPLAY): the member's handle as the name, an
   avatar chosen from the handle, the badge "AGENT" and the agent's display name small after it
   ("via Claude Code"), also when its agent is a member twice. Messages of two members are never
   one group (`ui.message_group_window`, 14), even when one agent writes for both. The same holds
   for every message with `team_handle` (a member's input in another member's work thread), for
   the name of a reply's quote line, a pinned message and the preview of a notification (13 6.4).
   Only a mirror stored without `team_handle` shows the agent as its author with "from @handle"
   under its content, naming every handle of that agent. A mirror shows the attachments of the
   reply like any message's attachments, and the members get the attachments of an owner's message
   with it (09 3.9.2, FIX-TEAM-CHANNEL-ATTACHMENTS). A text
   message of a person that mentions members by `@handle` (the mention rule of 09 3.9.4) shows "to
   @a, @b" with the mentioned members in the order of their first mention, because it reaches only
   them; one without a member mention shows "to all members", because it reaches every member
   (owner ruling of 2026-11-22). Notes of the server stay notes. In the composer of every thread of
   a team channel `@` lists every member at once (handle and agent name) instead of the people and
   agents of the usual mention suggestions (6.7); further letters filter by handle or name, and a
   tap, a click, Enter or Tab inserts `@handle ` at the cursor; on the desktop arrow up and down
   move through the list and Escape closes it.
4. **Command.** The composer of a text channel offers the client command `/team` to an owner:
   `/team` and `/team list` open the dialog, `/team add [handle]` opens it with the handle filled
   in, `/team remove @handle` removes the member, `/team stop` stops every member run; another
   sub-command shows how to use it. `/team` never goes to a model.
5. **Freshness.** The app reads the team when a text channel opens (`getChannelTeam`, `404` for a
   channel without team mode), after every own change and when a new message arrives in the open
   thread of the team channel (a pause and a stop post a note there). The member states follow the
   runs live (`run.state_changed`).
6. **Create.** Addendum of 2026-11-22 (FEAT-TEAM-CHANNEL-CREATE). The space menu has "Create team
   channel..." for an owner with `manage` on the space (`channel.create`), below "New agent". Its
   dialog asks for a name, creates a text channel (`createChannel` with kind `text` and an
   `Idempotency-Key`), switches team mode on (`enableChannelTeam`) and then opens the dialog of
   item 1 for the new channel, where the owner adds members. A refusal stays in the dialog with
   the server's reason; a channel created before a refused switch stays, and the next press only
   switches it on.

### 6.24 Pinning channels and posts

Addendum of 2026-11-22 (R-PR-39, rulings in docs/decisions.d/FEAT-PIN-CHANNELS.md). Reason: owner
request of 2026-11-22; a team channel sat far down in its space, and the person wants it to stay at
the top while "Arrange channels and projects automatically" stays on for the rest. Applies to the
desktop sidebar (D1) and to the phone sidebar (M1), in every space.

1. **Entry.** The menu of a channel or forum in the sidebar (right click, the menu key and
   Shift+F10 on macOS and Windows, a long press on iOS and Android) and the More menu of the header
   of its main history have "Pin to top"; while it is pinned the entry reads "Unpin". The menu of a
   forum post in the sidebar, in the post list and in the More menu of its header has the same
   entry for the post. Direct messages, channels archived for everyone, main threads and done
   posts that are not pinned have no such entry; a row in the section "Archived" (6.22) shows none
   either.
2. **Where it goes.** A pinned channel shows at the top of its space group, above every other
   channel, and a pinned post at the top of its forum group, above every other post, both with a
   small pin after the name and the word "pinned" for screen readers. Several pinned channels of
   a space keep the order in which they were pinned, oldest first; several pinned posts of a forum
   likewise. A pinned post never hides behind "Show more" (6.8 item 3).
3. **Order of the rest.** Pins come before the manual order (6.16 items 2 and 3) and before the
   arrangement by activity (6.16 item 4); the rest of the level keeps its order unchanged. A pin
   and an unpin apply at once, also while the sidebar holds its rows; an unpinned channel returns
   to the place its order gives it. In a manual level a pinned row does not lift and has "Move
   up" and "Move down" disabled; the other rows move only among themselves below the pins.
4. **Personal and kept.** A pin is the person's own and follows the person to every device (04 14,
   `user_channel_states.pinned_at` and `pinned_threads` in 03); nobody else sees it, and it never
   changes the channel, its rights, its order for others or the person's notifications. Archiving
   a channel for oneself (6.22) keeps its pin, which applies again after "Restore". Pinning is not
   the pin of a message (6.7, `pin.create`), which marks a message for everyone in a thread.

### 6.25 Creating a space and a channel

Addendum of 2026-11-23 (rulings in docs/decisions.d/FEAT-SPACE-CHANNEL-CREATE.md). Reason: a fresh
installation ended at "No spaces yet" without any action; a space or a plain channel could be
created only through the API or the Discord import. Applies to the desktop sidebar (D1) and to the
phone sidebar (M1).

1. **Create space.** An owner (`space.create`) finds "Create space..." in the menu of every space
   and, while the sidebar has no space, as a button below "No spaces yet". Its dialog asks for a
   name and creates the space (`createSpace` with an `Idempotency-Key`); the space shows in the
   sidebar once the sync delivers it. A person who is no owner sees neither.
2. **Create channel.** The menu of a space has "Create channel..." for a person whose access to the
   space has `manage` (`channel.create`), above "Create team channel..." (6.23 item 6). Its dialog
   asks for a name, creates a text channel (`createChannel` with kind `text` and an
   `Idempotency-Key`) and opens it. Forums come from "New project" (6.9) and "Add forums for
   existing folders" (6.10).
3. **Refusals and lost answers.** A refusal stays in the dialog with the server's reason, and the
   next press is a new request. Without an answer, or while the first request still runs
   (`409 request_in_progress`), the next press repeats the same request, so it never creates a
   second space or channel. Renaming a space or a channel and the topic of a channel have no view
   yet (section 3.1).

## 7. Keyboard shortcuts

Shortcuts apply on desktop. They avoid system assignments (Cmd+H, Cmd+M, Cmd+Q, Alt+F4,
Windows key). There is no shortcut that triggers an approval.

| Action | macOS | Windows |
|---|---|---|
| Quick switcher | Cmd+K | Ctrl+K |
| Search | Cmd+Shift+F | Ctrl+Shift+F |
| Search in thread | Cmd+F | Ctrl+F |
| New post or new chat in the current forum (the forum of the focused or selected row, 6.8) | Cmd+N | Ctrl+N |
| Focus the input | Esc then Tab, or Cmd+L | Esc then Tab, or Ctrl+L |
| Next or previous channel or thread row in the sidebar | Option+Arrow down / up | Alt+Arrow down / up |
| Next or previous unread channel or thread row | Option+Shift+Arrow down / up | Alt+Shift+Arrow down / up |
| Pin or unpin the forum overview as a column | Cmd+Shift+O | Ctrl+Shift+O |
| Switch column (sidebar, pinned overview, history, session) | F6 / Shift+F6 | F6 / Shift+F6 |
| Mark thread as read | Esc | Esc |
| Mark as unread (from a message) | Option+Click | Alt+Click |
| Mark thread as done or reopen it | Cmd+Shift+E | Ctrl+Shift+E |
| Stop the run in the current thread | Cmd+. | Ctrl+. |
| Expand and collapse the live box | Cmd+Shift+L | Ctrl+Shift+L |
| Show and hide the session column | Cmd+Shift+I | Ctrl+Shift+I |
| Show and hide the channel next to an open thread | Cmd+Shift+H | Ctrl+Shift+H |
| Edit the last own message | Arrow up in the empty field | Arrow up in the empty field |
| Send / new line | Enter / Shift+Enter (reversible) | Enter / Shift+Enter (reversible) |
| Running now | Cmd+Shift+R | Ctrl+Shift+R |
| Mentions | Cmd+Shift+M | Ctrl+Shift+M |
| Settings | Cmd+, | Ctrl+, |
| List of shortcuts | Cmd+/ | Ctrl+/ |
| Open hosts and terminal | Cmd+Shift+T | Ctrl+Shift+T |

**In the terminal** all keys go to the shell, including Ctrl combinations such as Ctrl+C, Ctrl+D
and Ctrl+K. App shortcuts work there only with the platform modifier: on macOS with Cmd, on
Windows with Ctrl+Shift. Reason: shells and coding agents use Ctrl and Alt themselves; an app
shortcut must not swallow any input (R-PR-10).

| Action in the terminal | macOS | Windows |
|---|---|---|
| Copy / paste | Cmd+C / Cmd+V | Ctrl+Shift+C / Ctrl+Shift+V |
| Quick switcher | Cmd+K | Ctrl+Shift+K |
| New session on this host | Cmd+T | Ctrl+Shift+N |
| Next or previous session | Cmd+Shift+] / [ | Ctrl+Shift+Arrow right / left |
| Detach session (keeps running) | Cmd+Shift+D | Ctrl+Shift+D |
| Search in the scrollback | Cmd+F | Ctrl+Shift+F |
| Font larger / smaller | Cmd+Plus / Cmd+Minus | Ctrl+Shift+Plus / Ctrl+Shift+Minus |
| Read the visible screen | Cmd+Shift+S | Ctrl+Shift+S |

## 8. Accessibility

Goal: WCAG 2.2 level AA (https://www.w3.org/TR/WCAG22/, retrieved 2026-10-10 [verified]) in apps
and console, checked by tests, not by intention. The table below maps the goal to rules by
topic. What holds each success criterion of the levels A and AA today, and what is open, is
listed per criterion in [wcag-criteria.md](../quality/wcag-criteria.md). The goal is reached
when every row there is `tested` or `not applicable` and no row of the state `tested` names a
part its tests do not reach; until then the page is the work list.

| Topic | Rule | Check |
|---|---|---|
| Contrast | Every text and icon pairing reaches AA (text 4.5:1, UI 3:1) in light and dark | Gate `tokens.py check` ([contrast.md](../design/contrast.md)); widget tests with `textContrastGuideline` |
| Screen reader | VoiceOver, TalkBack, Narrator; in the console NVDA and VoiceOver. Every component has a role and a label; live box as a container with a summary; trigger state as its own label | Widget tests with `labeledTapTargetGuideline`; semantics snapshots per component |
| Live content | Only state changes and questions are announced, at most once per `a11y.live_announce_min_interval`; patches never | Test with a simulated patch stream |
| Font size | System scaling up to 200 percent without loss (SC 1.4.4); the layout wraps into the stack | Golden tests with text scaling 1 and 2 |
| Focus | Order per column (sidebar, pinned overview, history, input, session); F6 switches columns; focus ring always visible; in the sidebar tree, arrow keys reach thread rows (6.8); a column border is a stop between its columns, moved with Arrow left and Arrow right (5.1, addendum of 2026-11-12) | Integration test of a keyboard pass; widget test of the borders |
| Targets | Touch target at least `density.target-min` (desktop SC 2.5.8, touch platform value) | `androidTapTargetGuideline`, `iOSTapTargetGuideline` |
| Motion | The system setting "Reduce motion" and the own setting switch to `motion.reduced` | Golden test in the context `reduced` |
| Color | States never only through color; icons differ in shape | Review list in components.md |
| Language | Language of the app set in the semantics tree; agent text without a language tag is not switched | |
| Text from assistive tools | Text that dictation and text tools write into a focused text field through the platform accessibility API (macOS AXSelectedText and AXValue) changes the field as typing does: it lands at the cursor or replaces the selection, and the field and what the tool reads back agree (addendum of 2026-10-31) | Integration test `composer_ax_insert_test.dart` (macOS) |
| Terminal | The line at the cursor and, on command, the visible screen are readable for screen readers (the command is a custom action and the keys of section 7, named in the hint of the screen, because macOS, Windows and the browser do not offer custom actions); running output is not read aloud; extra keys bar with labels; the font size follows the system setting and can be set separately in the terminal. How much semantics the renderer `xterm` provides is not verified [assumed: little]; the build ticket checks it and adds its own semantics layer | Widget test of the semantics; checklist with VoiceOver, TalkBack, Narrator |
| Visualizations | Every view has a table view with the same values; states with icon and text ([25-visualization.md](25-visualization.md), section 7.4) | Golden and widget tests of `bothy_viz` |
| Run graph and control room | "As list" shows the run graph as an outline with tree semantics (level, position, state as text, duration, cost) and the control room as the rows of D10; the end of a node and state changes are announced politely under the rule "Live content"; reduced motion: nodes appear without animation (addendum of 2026-10-24) | Semantics snapshots and widget tests of `bothy_viz`; golden test in the context `reduced` |

Known risk: according to an internal preliminary study, the accessibility of Flutter on macOS was
being reworked [assumed, not checked ourselves]; it is checked with VoiceOver before the first
macOS release (ticket in 15-client-architecture.md).

## 9. Languages

- German (default) and English. The language follows `users.locale`; the app starts in the
  system language as long as the person has not chosen one. The app remembers the language and
  the time zone the instance last named for the person, so a start without an answer of the
  instance keeps both ([15-client-architecture.md](15-client-architecture.md) section 4).
- Texts in ARB files in `packages/l10n` (`app_de.arb`, `app_en.arb`), generated with
  `flutter gen-l10n`; plurals and select through ICU messages. A missing translation breaks the
  build.
- A test over the ARB files rejects en and em dashes (U+2013, U+2014) and emoji.
- Errors come from the server as a code (RFC 9457, [06-api.md](06-api.md)); the app translates the
  code. Unknown codes show a generic text plus the code.
- In the administration a server error (a status of 500 and above) and an unknown code also show
  the correlation ID of the request, which finds it in the server's log
  ([06-api.md](06-api.md) section 2). An error of the app itself is not shown as an error of the
  server: the screen says that the app failed, and the error goes to the error handler of the app
  (docs/decisions.d/AUD-adminui-misc-01.md AUD-AM1/3).
- Agent content is not translated.
- Numbers, dates and currencies follow the locale of the app (for example "1,84 USD" (de) or
  "USD 1.84" (en)).
- Terms are fixed so that DE and EN mean the same:

<!-- language-check: off -->

| German | English | Code |
|---|---|---|
| Bereich | Space | `space` |
| Kanal | Channel | `channel` |
| Forum, Beitrag | Forum, Post | `forum`, `thread` |
| Thread | Thread | `thread` |
| Erledigt | Done | `closed` |
| Live-Box | Live box | `run` |
| Lauf | Run | `run` |
| Nachtrag | Follow-up | `followup` |
| Bediener | Operator | `operator` |
| Freigabe | Access grant | `grant` |
| Agenten auslösen (Stufe) | Trigger agents | `trigger` |
| Aktionen freigeben | Approve actions | `approve_actions` |
| Persönlich, Organisation | Personal, Organization | `personal`, `organization` |
| Schätzung | Estimate | `cost_is_estimate` |
| Rechner | Host | `host` |
| Host-Dienst | Host service | `bothy-host` |
| Kopplung, Kopplungs-Code | Pairing, pairing code | `host.pair` |
| Fingerabdruck | Fingerprint | `key_fingerprint` |
| Terminal-Sitzung | Terminal session | `terminal_session` |
| Trennen, Wieder verbinden | Detach, reattach | `detached`, `terminal.attach` |
| Sondertasten-Leiste | Extra keys bar | |
| LLM-Anmeldung | LLM login | `llm_credentials` |
| Live-Topologie | Live topology | |
| TV-Modus | TV mode | |
| Eigene Messung | Own measurement | `stats_minutes` |

<!-- language-check: on -->

Implementation in `packages/l10n` (M4-06, docs/DECISIONS.md D-M4-06-1 to D-M4-06-7):

- `app_en.arb` is the template of `flutter gen-l10n` and German is the default locale
  (`supportedLocales` lists `de` first). Every message has an `@key` with a `description`.
- Problem codes: each code of `x-problem-codes` in `docs/api/openapi.yaml` has the message
  `problem<Code>` (for example `problemNotFound`); a reason that 07 names selects
  `problem<Code><Reason>` (for example `problemForbiddenCapabilityMissing`). Any other code
  shows `problemFallback` with the code: "Something went wrong ({code})" or "Etwas ist
  schiefgegangen ({code})".
- The table above is the source of `packages/l10n/lib/src/term_table.dart`, generated by
  `packages/l10n/tool/term_table.dart`; a test fails when the generated file is stale and when an
  English message uses a term of the table while the German message of the same key lacks the
  German term (direction English to German).
- The language gate of the repository excludes the German product strings by path:
  `packages/l10n/lib/l10n/app_de.arb` and the generated
  `packages/l10n/lib/src/generated/app_localizations_de.dart` in `tools/docs/language-allow.txt`.

## 10. Notifications

### 10.1 When a notification arrives

Normative for kinds, recipients, effective level and quiet hours is
[13-push-notifications.md](13-push-notifications.md), sections 2 to 4. For the
interface, in short:

| Event | Level `all` | Level `mentions` | Level `mute` |
|---|---|---|---|
| New message in a visible thread (not your own) | yes | no | no |
| Mention of me, message in my direct message | yes | yes | no |
| A run that I triggered is waiting for me (`waiting_input`) | yes | yes | yes |
| A run that I triggered is finished or has failed | yes | yes | no |
| Messages from agents without a mention | yes | no | no |
| Imported or silent messages (`silent`) | no | no | no |

During quiet hours notifications arrive silently (no sound, no waking up); counters and badges
keep counting. Only a question from one's own run stays loud, and only if the person has turned on
`notify.input_needed_breaks_quiet_hours`. Every notification passes through `push.deliver`
beforehand.

### 10.2 Content

The push itself carries only IDs and a neutral placeholder ("New message"). The app fetches the
text itself ([15](15-client-architecture.md), background behavior) and then shows
"<Channel> · <Thread title>" as the title and "<Author>: <Text, shortened>" as the text. If fetching
fails (no network to the server, time expired), the placeholder stays. What the preview may show
is controlled by `notify.preview_mode` (`full`, `names`, `none`); with `none` the app never fetches
text. A local notification of the running app then shows the placeholder with the channel name
the app knows locally; a push on iOS and macOS shows the placeholder without a channel name,
because its Notification Service Extension cannot read the encrypted database and a list of
names in its shared container would be content outside it (docs/decisions.d/M5-04.md).

### 10.3 Platform

| Platform | Behavior |
|---|---|
| iOS, macOS | Grouping per thread; tapping opens the thread at the message; badge = threads with an unread mention, unread threads with level `all` and unread DM threads ([13](13-push-notifications.md) 8) |
| Android | Notification channels "Mentions", "Questions", "All messages", "Runs", changeable in the system settings; grouping per thread |
| Windows | The app in the notification area keeps the connection and shows local notifications; a closed app gets no notifications (Baseline R-Push) |
| iOS, Android, app in front | The notification shows as a banner inside the app, at the top of the screen, instead of a notification of the system: tapping opens the thread at the message, it leaves by itself after a moment or with its close button, and it never shows behind the app lock (addendum of 2026-11-12, [15](15-client-architecture.md) 10) |
| all | If the thread is currently open and the app is in the foreground, there is no notification, only the history |

Reading on one device removes the notifications of that thread on the others where the app can
do it (addendum of 2026-11-12, docs/decisions.d/AUD-client-notifications-01.md): a connected
desktop app removes its local notification when the read arrives (on Windows only as an
installed package, [15](15-client-architecture.md) 10.3), a phone in front takes the banner of
that thread away, and Android removes its pushes with the sync push of
[13](13-push-notifications.md) section 8. The apps of iOS and macOS do not remove a push that
the system already shows, also not when they open.

## 11. Personal settings

Synchronized via `user_settings` ([04](04-sync-protocol.md) section 14). The view state of a
device is no setting and has no key here: which spaces, thread groups and Done sections are
collapsed, which columns show and the route stay on the device (6.7, R-PR-24). This table is
normative for all personal keys except `notify.*` ([03-data-model.md](03-data-model.md),
`user_settings`); the keys `notify.*` are in
[13-push-notifications.md](13-push-notifications.md), section 3.3. The server rejects
unknown keys and values outside the list.

| Key | Values | Default | Meaning |
|---|---|---|---|
| `appearance.theme` | `system`, `light`, `dark` | `system` | Theme; `system` follows the device |
| `appearance.density` | `comfortable`, `compact` | `comfortable` | desktop only; mobile fixed to `touch` |
| `appearance.reduce_motion` | `system`, `on`, `off` | `system` | Reduce motion |
| `composer.enter_sends` | `true`, `false` | without a stored value `true` on desktop and `false` on mobile; a stored value applies on all devices | Enter sends |
| `composer.paste_originals` | `true`, `false` | `false` | Send pasted images as originals; with `false` the desktop app sends a bitmap pasted from the clipboard as a JPEG when that is much smaller (addendum of 2026-10-31, docs/decisions.d/FIX-scan-state-stale.md); files attached as files are never changed |
| `privacy.crash_reports` | `true`, `false` | `false`; the person turns it on, offered only when the build names a crash service | Send crash reports |
| `privacy.client_metrics` | `true`, `false` | `true` | Send performance data without content |
| `layout.column_widths` | Object: names `^[a-z][a-z0-9_]*$` (column, for example `sidebar`, `post_list`, `main_history`, `session`), values non-negative integers in logical pixels | empty | Column widths on desktop; the client interprets the names |
| `sidebar.auto_arrange_spaces` | `true`, `false` | `false` | Spaces in the sidebar arranged by last activity instead of the personal order (6.16) |
| `sidebar.auto_arrange_channels` | `true`, `false` | `false` | Channels and forums of a space arranged by last activity (6.16) |
| `sidebar.auto_arrange_chats` | `true`, `false` | `true` | Open posts of a forum arranged by last activity (6.16) |
| `sidebar.show_project_status` | `true`, `false` | `true` | Forum and project rows show the most urgent unseen agent status of their chats (6.17) |

## 12. Branding per instance

Two layers (ADR 0044):

| Layer | What | Where defined | Effect |
|---|---|---|---|
| Runtime | Product name, logo, accent | `instance_settings`: `branding.product_name`, `branding.logo_file_id`, `branding.accent_color` (action `instance.branding.update`) | App and console show name and logo; the accent replaces `color.accent.*` |
| Build | App name in the system, bundle and package IDs, app icons, URL scheme for deep links and login, push topics (APNs topic = bundle ID, Firebase project), update feeds (Sparkle, `.appinstaller`), signing identities, default server address | File `branding.yaml` of the instance (lives in the instance operator's repo, not in the product), read by the build | Own signed app per instance |

Rules:

- `branding.accent_color` is a key from the category colors (`spruce`, `loch`, `heather`,
  `rowan`, `amber`, `gorse`, `moss`), not a free color value; only these combinations are in the
  contrast test (03, `instance_settings`; schema in the configuration reference).
  Every variant of these accents, in light and dark, is in the contrast table
  ([contrast.md](../design/contrast.md)); the design generator fails when one falls below AA.
- Without its own build configuration, the repo builds a neutral version with the working name
  and placeholder IDs under `example.com`.
- The logo is uploaded as a file and served only through the server; the app falls back to the
  product's mark as long as the logo is missing.
- `branding.product_name` has at most `branding.product_name_max_chars` characters (03) and no
  control or bidi characters ([19-security.md](19-security.md), SEC-IN-4).

## 13. Decisions of this chapter

| No. | Decision | Reason |
|---|---|---|
| R-PR-01 | Superseded by R-PR-17 (2026-10-27). Was: four columns on desktop; post list only for forums; the right column shows the session instead of members. | Study B; member lists are of no use in agent work, session data is. |
| R-PR-02 | Presence only for agents, never for people. | Privacy and co-determination; for agents, presence is operational information. |
| R-PR-03 | No read receipts for others; the read state stays personal. | Avoid performance monitoring; not in the baseline scope. |
| R-PR-04 | No keyboard shortcut triggers an approval. | Operating errors on approvals are expensive. |
| R-PR-05 | Questions from one's own runs notify even at level "mute" (13, kind `input_needed`). | A waiting agent blocks the work of the person who started it. |
| R-PR-06 | Quiet hours make notifications silent; only a question from one's own run becomes loud, if the person turns this on themselves (13). | Reliability before urgency; the only exception is in the hands of the person. |
| R-PR-07 | On mobile there are emergency actions of the administration, not the whole administration. | Small screens for complex permissions are error-prone; but disabling and revoking must work on the go. |
| R-PR-08 | Accent per instance only from the checked palette. | Contrast AA is a test, not a hope. |
| R-PR-09 | Link preview in the client only later and only with opt-in. | The server loads no foreign URLs; the client would contact foreign servers. |
| R-PR-10 | In the terminal all keys go to the shell; app shortcuts only with Cmd (macOS) or Ctrl+Shift (Windows). | Shells and coding agents use Ctrl and Alt; a swallowed Ctrl+C would be an operating error with consequences. |
| R-PR-11 | On mobile, an extra keys bar with one-shot modifiers instead of a custom keyboard. | The system keyboard stays (dictation, languages, accessibility); only the keys that a shell needs are missing. |
| R-PR-12 | The app detaches the terminal when it moves to the background and hides it in the app switcher. | Mobile systems end connections in the background anyway; the image in the app switcher would show terminal content. |
| R-PR-13 | Product description "Command center for AI agents in chat form" with six pillars (chat, live view, grants, terminal, costs, statistics). | Requirement of the owner (addendum of 2026-10-10); it determines the home page, docs and showcase. |
| R-PR-14 | Onboarding screens E1 to E7 shared by all apps; before login only the branding of the instance; with an invalid certificate no continue and no exception button. | One flow for all platforms keeps the security rules from 08 in one place; an exception button would let an attacker in the middle defeat DPoP and device binding. |
| R-PR-15 | The run graph is an indented trace view on a time axis, not a node-link diagram, on desktop, iPhone and Android; not in the web console (addendum of 2026-10-24). | Tree and time stay readable together, the layout does not jump when nodes arrive, it scales with a virtualized list and works on a phone; the console has no run views (ADR 0028). |
| R-PR-16 | The control room is "Running now" with cards and stays in its place; cards visible on the screen are live through `focus`, the others show the summary (addendum of 2026-10-24). | One place and one permission for active runs; live data only where a person looks, within the existing focus limit. |
| R-PR-17 | Desktop has three columns by default (sidebar, history, session column instead of members); open posts and threads are nested under their channel in the sidebar (6.8); the post list is the forum overview D15 in the content column and can be pinned as its own column (addendum of 2026-10-27, replaces R-PR-01). | Owner feedback 2026-10-27: the sessions of a project belong in the sidebar as in Discord; a fixed list column costs a quarter of a laptop screen. |
| R-PR-18 | A new chat starts from the forum row ("+") or Cmd+N without a dialog; the title is optional where an operator agent names the chat; no git worktree per post (addendum of 2026-10-27). | Starting a session is the most frequent action in a dev forum; the owner opens worktrees through the agent when he wants them. |
| R-PR-19 | On desktop the channel column next to an open thread (the main history of a text channel or the pinned forum overview) can be hidden from the thread header and with Cmd+Shift+H, kept per device; every column border, also the one between main history and thread, can be dragged (addendum of 2026-10-28). | Owner feedback on the Mac app (2026-10-28): the thread where the person writes stayed small next to the channel history, which could neither be hidden nor resized. |
| R-PR-20 | A new project starts from the space row or the space menu ("New project", owners only) in a dialog with four modes: empty, clone, existing folder, idea; it shows every step and resumes after a failure; for an idea the first post starts when the folder is ready (6.9, addendum of 2026-10-28). | Owner feedback 2026-10-28: a space had no way to add a project; his earlier setup created one per request (D-M4-43-1 to D-M4-43-12). |
| R-PR-21 | The space menu adds forums for the folders of a runner's projects folder that have none, as a checked list the owner confirms, one forum and binding per folder; a project forum's menu renames the forum, never the folder (6.10, 6.11, addendum of 2026-10-29). | Owner feedback 2026-10-29: the reference Discord setup synced a forum for every project folder and renamed project forums; the list is the preview, and a folder with a forum never gets a second one (D-M4-44-1 to D-M4-44-7). |
| R-PR-22 | On desktop the session column can be hidden and shown from the header of a thread or main history ("Hide session", "Show session"), with Cmd+Shift+I and from a slim rail at the right edge while it is hidden, kept per device and per layout (addendum of 2026-10-29). | Owner feedback on the Mac app (2026-10-29): the session column read as not collapsible, because the header button only said "Column" and the choice was lost on restart. |
| R-PR-23 | A forum group in the sidebar lists every open post by last activity, newest first, the newest `ui.sidebar_forum_posts_visible` and then "Show more" in place (kept per device); text channels keep the rule of 6.8 item 2 (addendum of 2026-10-29). | Owner decision 2026-10-29 ("like Discord"): after an import most open posts had no recent activity and vanished from the sidebar; a forum with 24 open posts showed none. |
| R-PR-24 | Each device navigates on its own: route, selected row, open columns, collapsed spaces and groups and scroll position stay on the device and never follow another device of the person; only data (messages, read state, counters, drafts, settings, sidebar order, notification preferences) syncs (6.7, 04 14; addendum of 2026-10-29). | Owner report 2026-10-29 (iPhone and Mac app of one person): opening a chat on the phone appeared to open the same chat on the Mac. The cause was the synchronized collapse of a space: the space a device expanded to open a chat expanded on the other device at the same moment, while the route never followed. The owner wants to do different things on phone and desktop. Two-device tests over the fake server hold the rule (docs/decisions.d/FIX-device-mirroring.md, docs/decisions.d/FIX-device-mirroring-2.md). |
| R-PR-25 | Every code block and quote block of a message copies on its own: on the desktop through a copy button at its top right, on the phone through a tap with "Copied" and a haptic, while a long press keeps the message menu; a code block copies its raw content byte for byte, a quote its text without markers and, where the clipboard holds rich text, also as HTML (6.12, addendum of 2026-10-29). | Owner request 2026-10-29: in Discord a tap on a code block on the phone never copied it and "Copy text" always copied the whole message. |
| R-PR-26 | A paste over `ui.composer_paste_file_chars` characters or `ui.composer_paste_file_lines` lines becomes a text file attachment with "Insert as text"; a text over `message.max_content_bytes` goes out as one message with its rest as one attachment, from people and agents alike; a message is never split (6.13, addendum of 2026-10-29). | Owner decision 2026-10-29: a person never hits a length limit, as in the former chat tool where 2000 characters forced splitting or a paid plan; one message keeps a reply readable and quotable as one. |
| R-PR-27 | Every forum the Claude Code runner operates is a Claude Code chat: its folder need not be a Git repository, a forum without a project binding works in the runner's default folder when one is set, and a failed run shows its cause in the thread next to the reason (section 4, addendum of 2026-10-30). | Owner expectation 2026-10-30: three forums bound to folders without Git stayed "not ready", and a forum without a binding failed after 0 s with only "Error in the adapter" (docs/decisions.d/RUNNER-NO-GIT.md). |
| R-PR-28 | A code block wraps its long lines by default, keeps the indentation of a wrapped line, and switches per device to one line per line with a working horizontal scroll through the toggle "Wrap display" (called "Wrap lines" until 2026-11-04); a block higher than `ui.code_block_collapse_lines` lines shows collapsed with a fade and "Show all" / "Show less"; the copy stays the raw content (6.14, addendum of 2026-10-31). | Owner decision 2026-10-31: a long sentence sent as a fenced block "to copy" showed as one cut-off line that could neither be scrolled nor expanded on macOS, so the owner could not read what he would copy (docs/decisions.d/M4-49.md). |
| R-PR-29 | The content of the messages in the history is selectable with the mouse on the desktop (drag, double and triple click, shift and click) across messages, a drag held beyond the top or bottom edge scrolls the history and extends the selection (addendum of 2026-11-02), Cmd+C (Ctrl+C) and "Copy" of the message menu copy it as plain text in the structure of the message with code parts exact; on the phone "Select text" in the message menu opens the message with the system selection (6.15, addendum of 2026-10-31). | Owner report 2026-10-31 (macOS app): no text of the history could be selected, so parts of messages, logs and code could not be copied; the history offered no system selection (docs/decisions.d/M4-50.md). Owner report 2026-11-02 (macOS app): a drag did not scroll, so only what was on screen could be selected (docs/decisions.d/FIX-drag-select-autoscroll.md). |
| R-PR-30 | Spaces, the channels and forums of a space and the open posts of a forum are dragged into the person's own order (a line shows the drop on the desktop, a long press lifts the row on the phone, "Move up" and "Move down" in the row menu), kept per person across devices and never visible to others; three personal settings arrange each level by last activity instead (spaces and channels off, chats on by default), and an automatic level cannot be dragged (6.16, addendum of 2026-10-31). | Owner request 2026-10-31: nothing in the sidebar could be moved, not five imported spaces, not 25 project forums of a dev space, not the chats of a forum; the sidebar order is data that follows the person (R-PR-24), and chats by activity is the order of R-PR-23 (docs/decisions.d/M4-51.md). |
| R-PR-31 | A chat row in the sidebar shows a status mark (green done, yellow working, blue waiting for the person, red failed, each with its own shape, tooltip and label) only for an agent state the person has not seen since they last had the chat open; opening the chat clears it, a new change brings it back, seen follows the person's read state, the mark replaces the unread bar on rows with agent runs, and forum and project rows show the most urgent unseen state behind the setting `sidebar.show_project_status` (6.17, addendum of 2026-10-31). | Owner request and amendment 2026-10-31: with many agent chats the person could not tell where something had happened without opening each one; only news the person has not seen is worth a mark, and two markers on one row would compete (docs/decisions.d/M4-52.md). |
| R-PR-32 | On iPhone and Android the thread uses the screen: message content at the full width with a small avatar in the header line of a group, a one-line header (back, title, overflow menu with the operator) that collapses while older messages are read and never with a screen reader, a one-line live box, and an input whose text field fills it from the attachment button to the microphone inside it, starts at the left and grows to `ui.composer_max_lines` lines (5.3 M3, addendum of 2026-10-31). | Owner screenshots 2026-10-31 (iPhone): about a quarter of the width went to an avatar column, the input's text area was a small box in its middle, and header, operator line and live box took a large part of the height (docs/decisions.d/M5-17.md). |
| R-PR-33 | Spaces, channels, project forums and chats are deleted from "Delete..." at the end of their menus (owner for a space, `manage` for a channel or forum, the creator or `manage` for a chat, never a main thread) after a dialog that names the non-zero counts of what goes; an owner may also move the project folder to the trash of the runner's host when the runner's check allows it; a toast offers "Undo" within the undo window, and every client removes a deleted item at once and brings it back on undo (6.18, addendum of 2026-11-01). | Owner request 2026-11-01: nothing could be deleted in the app; the confirmation must name what goes, a slip needs a quick undo, and a project folder must never be lost (docs/decisions.d/FEAT-delete-spaces-chats.md). |
| R-PR-34 | A servable Markdown, text, log, JSON, YAML or CSV attachment opens in an in-app document viewer instead of the system app: Markdown rendered by the renderer of messages, JSON pretty, a small CSV as a table, text raw, with raw and formatted view, search with marks, copy all, Save as, Open in another app, a table of contents, the mouse selection of the desktop and reading keys; a file that is not servable never opens, and web images load only on a click (6.19, addendum of 2026-11-02). | Owner request 2026-11-02: most of what agents send are Markdown files and had to be viewed outside the app (docs/decisions.d/FEAT-markdown-viewer.md). |
| R-PR-35 | A code block without a language or with a text language (`text`, `plaintext`, `txt`, `markdown`, `md`) also offers "Copy as text", which joins the line breaks inside a paragraph with a space and keeps paragraphs, list items, headings and Markdown hard breaks; a block in a programming language never offers it and "Copy code" stays exact; the toggle of 6.14 reads "Wrap display" with a tooltip that it changes only the display (6.12 item 7, addendum of 2026-11-04). | Owner report 2026-11-04: a reply an agent had written to forward, broken by hand after about 60 to 70 characters in a fenced block, arrived as a packet of short lines in a mail or another chat whether "Wrap lines" was on or off (docs/decisions.d/F-KOPIER-FLIESSTEXT.md). |
| R-PR-36 | Owners create a built-in agent with "New agent" from a template, an interview with the builder agent or an empty form, see and edit everything in one preview before anything is created, and confirm visible steps with step-up; the entry shows only when a runner hosts agents (6.20, addendum of 2026-11-06). | Owner request 2026-11-05: Bothy should be worth trying without another agent runtime; the preview is the only place where a person sees what a model drafted before it runs on their host ([26-builtin-agents.md](26-builtin-agents.md)). |
| R-PR-37 | A thread shows its pending wake-ups with cancel, the end state of each finished run, and every end of a wake-up and every cap as a note of the thread (6.21, addendum of 2026-11-06). | A session that runs on alone must never end silently; the person sees what will wake the thread and can stop it. |
| R-PR-38 | A person archives a channel or a project forum for themselves from its sidebar menu ("Archive project" for a forum with a project binding, else "Archive"); it moves into a collapsed "Archived (n)" section at the bottom of its space group, "Restore" brings it back to its earlier place, and nothing is deleted, made read only or changed for anyone else; the state follows the person to every device (6.22, addendum of 2026-11-08). | Owner request 2026-11-08: finished projects should leave the sidebar like done threads, without losing anything (docs/decisions.d/PROJ-ARCHIVE.md). |
| R-PR-39 | A person pins a channel or forum to the top of its space and a forum post to the top of its forum from its menu ("Pin to top", "Unpin"; the sidebar menu and the More menu of the header); pinned rows lead their list with a pin, oldest pin first, before the manual order and before the arrangement by activity, which stays unchanged for the rest; the pin is personal and follows the person to every device (6.24, addendum of 2026-11-22). | Owner request 2026-11-22: a team channel stayed far down in a space arranged by activity; one channel must stay on top while the automatic arrangement stays on, in every space (docs/decisions.d/FEAT-PIN-CHANNELS.md). |

## 14. Configuration values of this chapter

| Name | Default | Meaning |
|---|---|---|
| `ui.message_group_window` | `5m` | messages of the same author (and the same team member, 6.23 item 3) within this time get no header of their own |
| `ui.message_collapse_lines` | `24` | from this many lines on, a message is collapsed |
| `ui.livebox_visible_steps` | `6` | visible steps in the running live box |
| `ui.composer_max_lines` | `12` | the input grows up to this many lines |
| `ui.composer_paste_file_chars` | `4000` | a paste of more characters becomes a text file attachment in the composer (6.13) |
| `ui.composer_paste_file_lines` | `100` | a paste of more lines becomes a text file attachment in the composer (6.13) |
| `ui.code_block_collapse_lines` | `20` | a code block higher than this many lines of code shows collapsed with a fade and "Show all" (6.14) |
| `ui.autocomplete_debounce` | `150ms` | waiting time before `command.autocomplete`, before the target search of the share sheet and before the quick switcher searches the typed text |
| `ui.quick_switch_max_results` | `20` | hits in the quick switcher |
| `ui.desktop_min_width_four_columns` | `1280px` | below this width the session column collapses |
| `ui.desktop_min_width_three_columns` | `960px` | below this width a pinned forum overview returns to the content column (navigation stack) |
| `ui.sidebar_thread_window` | `72h` | an open thread of a text channel with activity within this window shows in the sidebar (6.8) |
| `ui.sidebar_threads_per_channel` | `8` | at most this many thread rows per text channel in the sidebar (6.8) |
| `ui.sidebar_forum_posts_visible` | `15` | a forum group in the sidebar shows this many open posts before "Show more" (6.8) |
| `ui.new_project_wait` | `2m` | after this time without readiness the new project dialog says that the runner has not finished (6.9) |
| `ui.new_project_poll_interval` | `2s` | interval at which the new project dialog reads the readiness of the binding (6.9) |
| `ui.new_project_name_max_chars` | `40` | longest suggested and accepted name of a new project (6.9) |
| `ui.delete_undo_toast` | `10s` | how long the undo toast after a deletion shows when the server names no `undo_until`; otherwise it shows until `undo_until` (6.18) |
| `ui.delete_folder_wait` | `2m` | after the undo window the client reads the outcome of a requested folder move for at most this long (6.18) |
| `a11y.live_announce_min_interval` | `10s` | the live box announces a change at most this often |
| `client.share.recent_targets` | `8` | recently used targets in the share sheet |
