# Deploying River Club as a Grok Build app

River Club is a terminal game. The app is only its static download site: no
database, no auth, no secrets, no server logic.

## Requirements

- Visibility: **Public** (anyone with the link). The installer and the game
  fetch files with `curl` and Python: no browser, no cookies. Nothing may
  require sign-in or a JavaScript or bot challenge.
- The app is `https://river-club.apps.grok.bot`. Build with that URL, which is
  stamped into the game so it can update itself. Python 3.10+, standard library
  only:

      python3 build_release.py --update-url https://river-club.apps.grok.bot

- Serve the contents of `dist/publish/` at the site root, byte for byte. Do not
  minify, rewrite, or rename anything. `river-club` has no extension and is
  binary. `dist/` is gitignored, so either run the build as the app's build
  step or commit a copy of the output (for example as `public/`).
- Send `Cache-Control: no-cache` for `latest.json` and `river-club`, so the
  version file and the program never disagree.
- Keep the page in `site/index.html` as it is.
- Serve `get.ps1` as `text/plain; charset=utf-8`, or `irm ... | iex` on Windows
  receives bytes instead of a script.

## Layout in this repo

`public/` is a committed copy of `dist/publish/`, and `vercel.json` serves it
and sets the cache headers. After each build, refresh the copy:

    rm -rf public && cp -r dist/publish public

## Before publishing

    python3 -W error::ResourceWarning -m unittest

## After publishing

Check without signing in:

    H=https://river-club.apps.grok.bot
    curl -fsS $H/latest.json
    curl -fsS $H/river-club | sha256sum        # equals "sha256" above
    curl -fsS $H/get.sh | grep apps.grok.bot
    curl -fsSI $H/get.ps1 | grep -i content-type    # text/plain
    curl -fsSI $H/River-Club-Setup.cmd | grep -i content-disposition
