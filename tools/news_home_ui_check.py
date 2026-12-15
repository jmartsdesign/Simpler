"""(1.79.4 / 1.88.202) The library opens on its Home at the start when the site has published a tile never shown
on this PC - once: then the last tab chosen, as before. Checked in the code of the app (the choice of the tiles
counted as new: tools/site_news_check): at the start a tile not seen opens the Home, open (not folded), and marks
the tiles as seen; the Home opened for the news is not saved as the tab of the next start; the news read a little
after the start brings the Home too while the library is still on the tab the start opened. Prints NEWSHOME_OK or
NEWSHOME_FAIL <why>."""
import os
import re

root = os.environ.get("SIMPLER_APP") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "Simpler")


def read(f):
    return open(os.path.join(root, f), encoding="utf-8-sig").read().replace("\r\n", "\n")


bad = []
mw = read("MainWindow.cs")
i = mw.find("SiteNews.Unseen(newsIds, st.NewsSeen)")
blk = mw[i:i + 700] if i >= 0 else ""
if not blk:
    bad.append("the start does not look for tiles of the site never shown")
else:
    if '_libraryTab = "story";' not in blk:
        bad.append("a new tile does not open the Home at the start")
    if "SetLibraryCollapsed(false" not in blk:
        bad.append("a new tile leaves the library folded")
    if "MarkNewsSeen(newsIds);" not in blk:
        bad.append("the new tile is not marked as seen (the Home at every start)")
rows = read("MainWindow.LibraryRows.cs")
j = rows.find("void RememberLibraryTab()")
if j < 0 or 'if (_libraryNewsStart && _libraryTab == "story") return;' not in rows[j:j + 600]:
    bad.append("the Home opened for the news becomes the tab of the next start")
sn = read("MainWindow.SiteNews.cs")
k = sn.find("void StartSiteNews()")
if k < 0 or "SiteNews.Unseen(" not in sn[k:k + 1500] or "_libraryStartTab" not in sn[k:k + 1500]:
    bad.append("a tile read a little after the start does not bring the Home")
eng = read("Engine.cs")
if not re.search(r"List<string>\?\s+NewsSeen\s*\{\s*get;\s*set;\s*\}", eng):
    bad.append("no setting with the tiles seen")
print("NEWSHOME_FAIL " + "; ".join(bad) if bad else "NEWSHOME_OK a tile of the site never shown opens the library on its Home at the start, once; then the last tab chosen")
