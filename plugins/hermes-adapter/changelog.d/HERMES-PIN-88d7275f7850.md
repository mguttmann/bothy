### Changed

- Tested against Hermes Agent main `88d7275f7850` (new pin). Hermes' new `/mute` command is
  refused like every command that bypasses the server's run rules, and a person's `/mute` text
  stays a turn; the Feishu, DingTalk, WeCom, Weixin and QQ Bot toolsets left Hermes' core, so the
  tool class table no longer names them (an unknown toolset still counts as `host`).
