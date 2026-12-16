# todo-video-editor release

This directory is both:

1. the GitHub repository source for `goodluckekin-pixel/todo-video-editor`
2. the npm package source for `@chutuhao/todo-video-editor`

Current version: **0.3.5**

## What is included

```text
skills/todo-video-editor/    the agent skill
version.json                 skill self-update manifest
bin/cli.mjs                  npm installer/updater
package.json                 npm package metadata
```

## User install

For WorkBuddy and OpenFilm:

```bash
npx -y @chutuhao/todo-video-editor@latest install
```

Update:

```bash
npx -y @chutuhao/todo-video-editor@latest update
```

Skip environment repair:

```bash
npx -y @chutuhao/todo-video-editor@latest update --no-fix
```

Inspect install targets:

```bash
npx -y @chutuhao/todo-video-editor@latest check
```

## Agent Skills install

After the GitHub repo is public:

```bash
npx skills add goodluckekin-pixel/todo-video-editor \
  --skill todo-video-editor \
  -g -y
```

If the default branch is `master` instead of `main`, change the raw manifest URL in `.source.json` and this README accordingly.

## Todo Studio on macOS

The skill detects Todo.app in `/Applications` and `~/Applications` and uses the bundled CLI when it includes the `platform` provider. Set `TODO_VIDEO_EDITOR_RESOURCES` to a custom Todo `Contents/Resources` directory, or set `OPENFILM_BIN` to skip automatic detection.

The bundled CLI shares the project library and keeps its session and credentials under `$OPENFILM_HOME/todo-video-editor` (default `~/.openfilm/todo-video-editor`). Sign in once after switching. Other CLIs keep their existing home. Check the selected home with `python scripts/service.py status`. Login uses the Chutuhao device flow independently of Studio. Online media commands require a CLI with the `platform` provider.

## Skill self-update

The bundled `.source.json` points to:

```text
https://raw.githubusercontent.com/goodluckekin-pixel/todo-video-editor/main/version.json
```

Users can run:

```bash
python scripts/service.py update --check
python scripts/service.py update
```

## Publish GitHub

From this directory:

```bash
git init
git add .
git commit -m "release v0.3.5"
git branch -M main
git remote add origin https://github.com/goodluckekin-pixel/todo-video-editor.git
git push -u origin main
git tag v0.3.5
git push origin v0.3.5
```

If the repository already exists, use `git clone` first and copy these files into it instead of `git init`.

## Publish npm

```bash
npm login
npm publish --access public
```

`@chutuhao/todo-video-editor` is a scoped package, so `--access public` is required for the first publish.

## Release a new version

1. Bump version in:
   - `package.json`
   - `version.json`
   - `skills/todo-video-editor/SKILL.md`
   - `skills/todo-video-editor/openfilm.json`
   - `skills/todo-video-editor/scripts/service.py`
2. Change `version.json.package` to the new tag archive.
3. Commit, tag, push.
4. Publish npm.

Example for `v0.3.6`:

```json
{
  "name": "todo-video-editor",
  "version": "0.3.6",
  "package": "https://github.com/goodluckekin-pixel/todo-video-editor/archive/refs/tags/v0.3.6.zip"
}
```

## Notes

- No API keys or credentials are stored in this package.
- Sign-in goes directly to `api.chutuhao.com` via the device flow; the long-lived key is written into the user's OpenFilm `providers.json`. OpenFilm source is not modified.
- Runtime repair is handled by `doctor --fix`.
- Default preview is a self-contained HTML file (`preview.py standalone`): drawing code and all audio are inlined, so it survives after the agent task ends and needs no Studio. The Studio URL from `preview.py open` is session-level only. MP4 rendering requires explicit `--confirmed`.
