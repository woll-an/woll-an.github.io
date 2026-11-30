# annika wollschläger — personal website

A static site (plain HTML, CSS and ES modules, with no build step) hosted on GitHub Pages.

```
index.html                 home: splat hero (scroll story), about, work, projects, writing
writing/<slug>/            posts, one folder each: the "How robot arms move" series and standalone posts
assets/css/site.css        the whole design system
assets/js/hero.js          scroll story; lazy-loads hero-splats.js when WebGL2 is available
assets/js/hero-splats.js   three.js + Spark: three splat scenes that dissolve into each other
assets/js/arm-demo.js      <arm-demo> — interactive planar arm (forward / inverse / dynamics)
assets/js/posts.js         posts and series lists, used by the home page and the series pagers
assets/splats/*.spz        hero splats, produced by pipeline/
pipeline/                  model → splat pipeline (Python + Blender + Brush), see pipeline/README.md
```

## Run locally

```sh
python3 -m http.server 8791      # then open http://127.0.0.1:8791
```

Append `?hero=1`, `?hero=2` or `?hero=3` to the URL to pin the hero to one scene.

## Add a post

Copy a folder in `writing/`, edit the text, and add an entry to `posts` (standalone) or `series` in `assets/js/posts.js`. The home page lists them; there is no separate writing index. Math is KaTeX:
`$inline$` and `$$display$$`.

## Deploy to GitHub Pages

The site lives in `woll-an/woll-an.github.io`, and GitHub Pages serves the `main` branch root at
`https://woll-an.github.io`. Pushing to `main` redeploys it. For a custom domain later, add a `CNAME` file and set up
DNS as described in GitHub's Pages documentation.

Third-party code loads from jsDelivr: KaTeX, three.js 0.180 and Spark 2.4 (`@sparkjsdev/spark`). Fonts come
from Google Fonts.
