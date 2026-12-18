# workwithstudio.app

The public website for Studio: plain HTML, CSS and images. No build step and no server.

- `index.html`, `features.html`, `demo.html`, `compare.html`, `install.html`
- `demo/` holds read-only exports of four fictional Pinecrest items
- `assets/` holds the stylesheet and screenshots

Preview locally: `python3 -m http.server 8790 --directory site`, then open http://127.0.0.1:8790.

## Hosting (Cloudflare Workers static assets)

The site is served by a Worker named `workwithstudio` that only serves the files in `site/`. `wrangler.jsonc` at the repo root holds the settings, including the custom domains `workwithstudio.app` and `www.workwithstudio.app`.

To publish a change, from the repo root (logged in to Cloudflare with `wrangler login`):

```bash
wrangler deploy
```

It is not connected to GitHub, so pushing to `main` does not redeploy it. Run the command after changing anything in `site/`.

The hosted Studio at `studio.osborne.vc` is a separate system and is not affected.
