# mangalib
Parser module for [Melon](https://github.com/otaku-melons/melon) management system that provides support of [MangaLib](https://mangalib.me), [HentaiLib](https://hentailib.me) and [SlashLib](https://slashlib.me) sources.

For adult content mirrors parsing add mirror domain as additional key.
```Bash
melon parse 123-some-title --use mangalib --mirror hentailib.me
```

## Collections
Table of available keys for `melon collect` command.
| Key | Available | Description |
|---|---|---|
| **&#x2011;&#x2011;period** | ✅ | Number of hours until the current moment, which constitutes the data parsing period. |
| **&#x2011;&#x2011;filters** | ❌ | Filtering query string. |
| **&#x2011;&#x2011;pages** | ✅ | Number of requested catalog pages. |

## Custom settings
Parser settings can be changed by editing file `mangalib.json` in parser configuration directory.
___
```JSON
"token": ""
```
Token for [SocialLib](https://lib.social/) account t oaccess private content.
___
```JSON
"images_server": "main"
```
Image server identifier.

Available values: _main_, _secondary_, _compress_, _download_, _crop_.
___
```JSON
"add_moderation_status": false
```
Add moderation status in chapter extra data.
___
```JSON
"add_free_publication_date": false
```
Add free publication date in chapter extra data.