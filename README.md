# Founder Skills for coding agents

Portable Agent Skills generated from [Emotix's Founder skills](https://github.com/emotixco/claude-skills-founder). The skills cover idea validation, evidence tracking, competitor research, pricing, launch planning, fundraising, and related startup work. Use names such as `founder-validate-idea`, `founder-pricing-strategy`, and `founder-status`.

## Install and update

```sh
npx skills add 'JustAmply/claude-skills-founder/skills#codex/portable-founder-skills' -g --symlink --skill '*'
npx skills update -g --source JustAmply/claude-skills-founder
```

The `skills` CLI stores the portable copy in `~/.agents/skills` and can link it into harnesses that use a separate skill directory. Each skill ships its own conventions and evidence ledger rules. Skills share project notes under `founder/`, including notes created by the original Claude Code plugin.

## Upstream refresh

[UPSTREAM_COMMIT](UPSTREAM_COMMIT) records the source revision. Run these commands from a checkout of `codex/portable-founder-skills` to bring a new upstream revision into the fork:

```sh
git fetch --no-tags https://github.com/emotixco/claude-skills-founder.git main
python scripts/refresh_portable.py FETCH_HEAD
python scripts/refresh_portable.py FETCH_HEAD --check
git diff -- skills UPSTREAM_COMMIT
```

Commit the regenerated `skills/` and `UPSTREAM_COMMIT` and push them to this branch. The next `npx skills update -g --source JustAmply/claude-skills-founder` can then pick up those changes.

The MIT license and original attribution are included in every skill directory. See the [original repository](https://github.com/emotixco/claude-skills-founder) for the Claude Code plugin, examples, and evaluation history.
