# Vendored libraries

The panel draws the `.md` artifacts of a stage as HTML. Two libraries do it, and they are the
only third-party code the page runs:

- `marked` turns markdown into HTML.
- `DOMPurify` sanitizes that HTML before it reaches the page, because an agent wrote the markdown.

Both are copied here once, from the npm registry, at an exact version. The page loads them from
its own origin: no CDN, no install at run time, and it works without internet access.

The files are the libraries' own browser builds, unmodified. Each one defines a global
(`marked`, `DOMPurify`) when loaded as a classic script.

## marked

- Version: 18.1.0
- Source: https://registry.npmjs.org/marked/-/marked-18.1.0.tgz
- Integrity: sha512-PamYXWWWg2nboG3oX5Ffzpy3EFZROqZJK9hSlMmUnekp7TxPs5DcT95vwd46m73/exfKCRVMtgXoPMI4FEJL6w==
- Package file: `lib/marked.umd.js`
- File: `marked.js`
- SHA-256: f424dcb508fdf93e0137a970cfce8f3207ea2e3f37eca5f7556a52875683632a
- License: MIT, in `LICENSE-marked.txt`

## DOMPurify

- Version: 3.4.16
- Source: https://registry.npmjs.org/dompurify/-/dompurify-3.4.16.tgz
- Integrity: sha512-sqo+pNp3qRhCIpbgRi1y8Tgk27Bo2Ry7w0dC1NBeNTdZChWjz9Xb/KOoZbRP/R6pQZ80Qw8YhXw13hWWBbMRnQ==
- Package file: `dist/purify.min.js`
- File: `purify.js`
- SHA-256: 2c90a9b46d6463f26038a29b686e82bc91de01fdac9d5229e7cfe3b360134ea2
- License: Apache-2.0 or MPL-2.0 (your choice), in `LICENSE-DOMPurify.txt` and `LICENSE-DOMPurify-MPL.txt`

The files end with a `sourceMappingURL` comment. The maps are not shipped; a browser asks for them
only when its developer tools are open, and only from the panel's own origin.

## How to verify again

The `Integrity` value is the one the registry publishes for the package tarball. To check it, and
that the files here come out of that tarball:

```
npm view marked@18.1.0 dist.integrity dist.tarball
npm view dompurify@3.4.16 dist.integrity dist.tarball

dir=$(mktemp -d) && cd "$dir"
curl -fsSLO https://registry.npmjs.org/marked/-/marked-18.1.0.tgz
openssl dgst -sha512 -binary marked-18.1.0.tgz | base64 -w0     # must equal the Integrity above, after "sha512-"
tar xzf marked-18.1.0.tgz
sha256sum package/lib/marked.umd.js                               # must equal the SHA-256 above
```

Repeat for `dompurify-3.4.16.tgz` with `package/dist/purify.min.js`. Then compare the files in this
directory with the hashes above:

```
sha256sum marked.js purify.js
```

The panel's tests do the last comparison on every run.

## Updating

Pick the new exact versions, download the tarballs, check their integrity against the registry as
above, replace the files and the license texts, and update the version, integrity and SHA-256 values
in this file.
