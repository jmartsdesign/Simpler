"""(1.79.4 / 1.88.216) «Primo piano»: a tile of the site with the flag of the admin page opens its page by itself the
first time this PC has it, as if clicked - once (the choice: tools/site_news_check). Checked in the code of the app:
  OPEN:   a little after the start Simpler opens the first tile in primo piano never opened (SiteNews.FeaturedToOpen),
          also from the file kept on the PC (with «Controlla automaticamente gli aggiornamenti» off, or offline);
  WAIT:   only when Simpler is free (no work, no dialog, no final render, no other page open);
  ONCE:   it counts as opened only when the page opened (NewsFeaturedOpened, a setting): a site that does not answer
          tries again at the next start - and without a window (quiet);
  INSIDE: never the browser by itself.
Prints NEWSFEATURED_OK or NEWSFEATURED_FAIL <why>."""
import os
import re

root = os.environ.get("SIMPLER_APP") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "Simpler")


def read(f):
    try:
        return open(os.path.join(root, f), encoding="utf-8-sig").read().replace("\r\n", "\n")
    except OSError:
        return ""


bad = []
sn = read("MainWindow.SiteNews.cs")
k = sn.find("void StartSiteNews()")
start = sn[k:k + 1200] if k >= 0 else ""
if "OpenFeaturedNews()" not in start:
    bad.append("OPEN: the start does not open the tile in primo piano")
elif re.search(r"if \(!Settings\.Load\(\)\.UpdateCheck\) return;", start):
    bad.append("OPEN: with the updates not checked the tile in primo piano never opens")
f = sn.find("async Task OpenFeaturedNews()")
fn = sn[f:f + 2000] if f >= 0 else ""
if "SiteNews.FeaturedToOpen(" not in fn or "NewsFeaturedOpened" not in fn:
    bad.append("OPEN: the tile to open is not the first in primo piano never opened")
for w in ("IsBusy", "_finalRendering", "DialogBlocker()", "_ideasPanel != null"):
    if w not in fn:
        bad.append(f"WAIT: it does not wait for {w}")
a, b = fn.find("OpenNewsItem(it, true)"), fn.find("NewsFeaturedOpened = ")
if a < 0 or b < 0 or b < a or "if (!await OpenNewsItem(it, true)) return;" not in fn:
    bad.append("ONCE: it counts as opened before the page opened")
o = sn.find("async Task<bool> OpenNewsItem(")
oi = sn[o:o + 600] if o >= 0 else ""
if "if (!auto) UpdateCheck.Open(" not in oi or ", auto);" not in oi:
    bad.append("INSIDE: a page in the browser can open by itself, or the quiet opening is not asked")
ideas = read("MainWindow.Ideas.cs")
q = ideas.find("async Task<bool> OpenSitePage(SitePage page, bool quiet = false)")
if q < 0 or "if (quiet) CloseIdeas(); else IdeasUnreachable(page);" not in ideas[q:q + 6000]:
    bad.append("ONCE: a site that does not answer shows a window for a page the user did not ask")
eng = read("Engine.cs")
if not re.search(r"List<string>\?\s+NewsFeaturedOpened\s*\{\s*get;\s*set;\s*\}", eng):
    bad.append("ONCE: no setting with the tiles in primo piano already opened")
print("NEWSFEATURED_FAIL " + "; ".join(bad) if bad else "NEWSFEATURED_OK a tile in primo piano opens its page by itself once, when Simpler is free, only inside Simpler")
