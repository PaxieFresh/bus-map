# Sky Tower Transit: how this site follows Alahele

Sky Tower Transit is the Sky Tower edition of Alahele (https://github.com/PaxieFresh/alahele). The
engine, schedule, map and street addresses are Alahele's. This folder adds Sky Tower's name, emblem,
blue colours, resident manager contact line and translations, and makes Sky Tower the home.

## It updates by itself

`.github/workflows/follow-alahele.yml` runs every 15 minutes. When Alahele has published a new
build, or a new weekly street address list, it:

1. builds the Sky Tower site with `edition_skytower.py` (version follows Alahele: Alahele 2.1 makes
   Sky Tower Transit 12.1),
2. runs `check_site.js` in Chrome against the copy that is live now: the installed copy updates
   itself on one reload, saved settings carry over, addresses are found online and offline, no
   Alahele name shows, only Sky Tower's caches, WCAG 2.2 AA day and night, no sideways scroll,
   no page errors,
3. only then commits the new files and publishes the site.

Installed phones get the new version the next time the app is opened (the page always asks the site
first; a saved copy is used only with no signal). If any step fails, nothing is published, the live
site stays as it was, and GitHub emails the repo owner. Actions › Follow Alahele › Run workflow
rebuilds right away.

GitHub turns off scheduled jobs after 60 days without repo activity. The weekly address list makes a
commit here every week, which keeps it on. If the Actions tab ever says the workflow is disabled,
press Enable.

## Files

- `edition_skytower.py`: makes the Sky Tower site from the Alahele site folder (page, offline
  worker, street address list).
- `teal_blue.py`: the teal to blue colour math it uses.
- `provenance.py`: the originality check (fails over 2% shared with the old ohbus page).
- `check_site.js`: the browser check above.
- `Sky Tower Transit v10.1 index.html`: read only for Sky Tower's own pieces (emblem, colours,
  contact line, Sky Tower phrases). Keep it.
- `alahele-version.json`: the Alahele build the live site was made from.

## By hand

```
python3 edition_skytower.py <alahele site folder> "Sky Tower Transit v10.1 index.html" <out> --check <ohbus index.html>
```

The ohbus page is https://github.com/breck7/ohbus at commit b5005f26f6f009a7c3e8bf2481120c9f258b0330.
