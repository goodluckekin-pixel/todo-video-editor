# todo-video-editor release

This directory is both:

1. the GitHub repository source for `goodluckekin-pixel/todo-video-editor`
2. the npm package source for `@chutuhao/todo-video-editor`

Current version: **0.3.12**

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
git commit -m "release v0.3.12"
git branch -M main
git remote add origin https://github.com/goodluckekin-pixel/todo-video-editor.git
git push -u origin main
git tag v0.3.12
git push origin v0.3.12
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

Example for `v0.3.12`:

```json
{
  "name": "todo-video-editor",
  "version": "0.3.12",
  "package": "https://github.com/goodluckekin-pixel/todo-video-editor/archive/refs/tags/v0.3.12.zip"
}
```

## Notes

- **Creation follows OpenFilm.** Before making or changing a picture, read `npx -y openfilm@latest skill openfilm/film` in full and draw frames with a pure `frame(t)`, one shot per page. The Todo Studio Gateway is a **materials supplier only** — `get image` / `get video` produce assets for `assets/`, never the picture itself.
- No API keys or credentials are stored in this package.
- Sign-in goes directly to `api.chutuhao.com` via the device flow; the long-lived key is written into the user's OpenFilm `providers.json`. OpenFilm source is not modified.
- Runtime repair is handled by `doctor --fix`.
- Default preview is the native OpenFilm Studio page (`preview.py studio`, start it as a long-running background task so Studio stays alive). Media generation calls the Todo Studio Gateway directly (`service.py get`) with no provider plugin registered in OpenFilm. MP4 rendering requires explicit `--confirmed`.
- **Attribution:** this skill follows OpenFilm's native film conventions and calls the local `openfilm` CLI. It references the OpenFilm project (MIT License). See `skills/todo-video-editor/NOTICE.md` for the full attribution, OpenFilm's copyright/license notice and trademark note; the skill itself is MIT (root `LICENSE`). This is not an official OpenFilm product and does not modify OpenFilm's source.
