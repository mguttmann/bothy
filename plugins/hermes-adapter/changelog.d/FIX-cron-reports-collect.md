### Fixed

- Hermes cron jobs no longer open a new post in the target forum on every run. A cron delivery
  (recognised by Hermes' `job_id` or its `Cronjob Response:` header) goes to the collect channel:
  `hermes_adapter.cron_channel`, or the channel named `Cronjobs` the agent may write in the same
  space. In a forum each job keeps one post and every run is a new message in it. Without such a
  channel all runs share one `Cronjobs` post in the target forum; `hermes_adapter.cron_channel:
  off` restores the post per run. Other reports keep their target.
