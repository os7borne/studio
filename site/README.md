# workwithstudio.app

The public website for Studio: plain HTML, CSS and images. No build step and no server.

- `index.html`, `features.html`, `demo.html`, `compare.html`, `install.html`
- `demo/` holds read-only exports of four fictional Pinecrest items
- `assets/` holds the stylesheet and screenshots

Preview locally: `python3 -m http.server 8790 --directory site`, then open http://127.0.0.1:8790.

## Host it on Cloudflare Pages

1. In the Cloudflare dashboard, go to **Workers & Pages**, then **Create**, then **Pages**, then **Connect to Git**, and choose this repository.
2. Build settings: framework preset **None**, build command empty, build output directory **site**.
3. After the first deploy, open the project's **Custom domains** tab and add `workwithstudio.app`. Because the domain is already on Cloudflare, it adds the DNS record for you. Add `www.workwithstudio.app` too if you want it to work.

Every push to `main` redeploys the site.

The hosted Studio at `studio.osborne.vc` is a separate system and is not affected.
