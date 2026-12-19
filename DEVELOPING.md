# Developing

The site is static. `build.py` turns the list in `README.md` into every page.

## Build

```sh
CONTACT_EMAIL=you@example.com python3 build.py
```

This writes `index.html`, `about/index.html`, `contact/index.html`, `sitemap.xml`,
`robots.txt` and `site.webmanifest`. The contact address is read from `CONTACT_EMAIL`
and is written only into `contact/index.html`. If `CONTACT_EMAIL` is not set, the contact page contains `YOUR_EMAIL_HERE` (4 places in
`contact/index.html`): replace it with the real address.
Python 3 standard library only.

Commit the generated files. The site is served as-is (for example with GitHub Pages
from the `main` branch, root folder).

## Edit the list

`README.md` is the data source. Keep this shape:

```md
# 1. [Site name](https://example.com/)
  * Instagram
    * [Followers](https://example.com/free-instagram-followers)
    * [Likes](https://example.com/free-instagram-likes)
```

- A line starting with `# n. [Name](url)` starts a website.
- Two-space bullets are platforms. Four-space bullets are services with a link.
- Links containing `aff=` are marked `rel="sponsored"` automatically.
- A website listed in the numbered list at the top but without its own section is shown
  as a link only.

After editing, run the build again.

## Performance notes

- All CSS and JavaScript is inlined per page. There is no render-blocking request.
- Fonts (Anton, Fira Sans) are self-hosted in `fonts/`, subset to Latin, and preloaded.
- Google Analytics and Microsoft Clarity load only after the first user interaction,
  so they do not count against load performance.
- `fonts/*.woff` were made with `pyftsubset`, for example:
  `pyftsubset Anton-Regular.ttf --unicodes="U+0020-007E,U+00A0,U+00A9,U+00B7,U+2013,U+2014,U+2018,U+2019,U+201C,U+201D,U+2026" --flavor=woff --no-hinting --output-file=fonts/anton-400.woff`
