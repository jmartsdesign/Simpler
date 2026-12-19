using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace Simpler
{
    /// <summary>(1.79.3) The tiles of the start box that the site
    /// decides (SiteNews: rodluc.com/simpler/inapp/news.json), where «Modelli gratuiti» was - which comes back when the
    /// site has nothing for this version, or was never reached. A tile opens its page in the space of the view (as the
    /// roadmap: only rodluc.com/simpler/inapp/ inside), or in the browser (rodluc.com, github.com).</summary>
    public sealed partial class MainWindow
    {
        static readonly Geometry NewsIcon = Geometry.Parse("M4 5h16v14H4z M7 9h10 M7 12h10 M7 15h6");

        /// <summary>The tiles of the site for this version and language, from what is kept on the PC (nothing: none).</summary>
        List<FrameworkElement> NewsTiles()
        {
            var outp = new List<FrameworkElement>();
            List<SiteNews.Item> items;
            try { items = SiteNews.Cached(SettingsDialog.Version, L.Lang == "it" ? "it" : "en", DateTime.Today); }
            catch { return outp; }
            foreach (var it in items) outp.Add(NewsTile(it));
            return outp;
        }

        FrameworkElement NewsTile(SiteNews.Item it)
        {
            System.Windows.Media.Imaging.BitmapImage? img = null;
            try
            {
                var bmp = new System.Windows.Media.Imaging.BitmapImage();
                bmp.BeginInit(); bmp.CacheOption = System.Windows.Media.Imaging.BitmapCacheOption.OnLoad; bmp.DecodePixelWidth = 300;
                bmp.UriSource = new Uri(SiteNews.PictureFile(it.Picture)); bmp.EndInit(); bmp.Freeze();
                img = bmp;
            }
            catch { img = null; }          // (a picture that does not open: the gradient with the icon)
            var pic = new Border
            {
                Width = 128, Height = 72, CornerRadius = new CornerRadius(6), BorderThickness = new Thickness(1), BorderBrush = Theme.B(Theme.Line),
                Background = img != null ? new ImageBrush(img) { Stretch = Stretch.UniformToFill } : new LinearGradientBrush(Theme.C("#1D3766"), Theme.C("#3A2A12"), 35),
            };
            if (img == null)
            {
                var ic = Theme.Icon(NewsIcon, Theme.Warm, 30, 1.6);
                ic.HorizontalAlignment = HorizontalAlignment.Center; ic.VerticalAlignment = VerticalAlignment.Center;
                pic.Child = ic;
            }
            var cap = new TextBlock { Text = it.Title, FontSize = 11.5, Foreground = Theme.B(Theme.TextSoft), MaxWidth = 140,
                                      TextTrimming = TextTrimming.CharacterEllipsis, Margin = new Thickness(0, 4, 0, 0), HorizontalAlignment = HorizontalAlignment.Center };
            var tile = new StackPanel { Margin = new Thickness(14, 0, 0, 0), VerticalAlignment = VerticalAlignment.Center, Cursor = System.Windows.Input.Cursors.Hand,
                                        Background = Brushes.Transparent,
                                        ToolTip = it.Inside ? L.T("Dal sito di Simpler. La pagina si apre qui, nello spazio della vista: «Torna alla scena» la chiude")
                                                            : L.T("Dal sito di Simpler: si apre nel browser") };
            tile.Children.Add(pic);
            tile.Children.Add(cap);
            tile.MouseEnter += (_, __) => pic.BorderBrush = Theme.B(Theme.Accent);
            tile.MouseLeave += (_, __) => pic.BorderBrush = Theme.B(Theme.Line);
            tile.MouseLeftButtonUp += async (_, e) =>
            {
                e.Handled = true;
                AppLog.Write("site news: open " + it.Id);
                await OpenNewsItem(it, false);
            };
            return tile;
        }

        /// <summary>The page of a tile: in the space of the view, or in the browser. (1.79.4) auto: opened by itself (a tile
        /// «in primo piano»): only inside Simpler, and quietly when the site does not answer. -> it opened.</summary>
        async Task<bool> OpenNewsItem(SiteNews.Item it, bool auto)
        {
            if (!it.Inside) { if (!auto) UpdateCheck.Open(it.Page); return !auto; }
            return await OpenSitePage(new SitePage(it.Page, "/simpler/inapp/", it.Title, NewsIcon, "Apro la pagina…",
                "«Torna alla scena» chiude la pagina", "Chiude la pagina e torna alla vista con la scena",
                "La pagina non è raggiungibile ora", "news " + it.Id, Array.Empty<string>()), auto);
        }

        /// <summary>(1.79.4) A tile «in primo piano» (the flag of the admin page of the site: an important fix, a major release)
        /// opens its page by itself the first time this PC has it - as if clicked - once: the news a user could ignore by
        /// not clicking. It waits for Simpler to be free (no work, no dialog, no final render, no other page open) up to a
        /// minute; a site that does not answer: tried again at the next start.</summary>
        async Task OpenFeaturedNews()
        {
            SiteNews.Item? it;
            try { it = SiteNews.FeaturedToOpen(SiteNews.Cached(SettingsDialog.Version, L.Lang == "it" ? "it" : "en", DateTime.Today), Settings.Load().NewsFeaturedOpened); }
            catch { return; }
            if (it == null) return;
            for (int i = 0; i < 30 && (IsBusy || _finalRendering || DialogBlocker() != null || _ideasPanel != null || _ideasOpening); i++)
                await Task.Delay(2000);
            if (IsBusy || _finalRendering || DialogBlocker() != null || _ideasPanel != null || _ideasOpening)
            { AppLog.Write("site news: «primo piano» " + it.Id + " not opened, Simpler busy: at the next start"); return; }
            AppLog.Write("site news: «primo piano» " + it.Id + " opens by itself");
            if (!await OpenNewsItem(it, true)) return;
            try
            {
                var s = Settings.Load();
                s.NewsFeaturedOpened = SiteNews.MarkSeen(new[] { it.Id }, s.NewsFeaturedOpened);
                s.Save();
            }
            catch (Exception ex) { AppLog.Write("site news: «primo piano» not kept: " + ex.Message); }
            MarkNewsSeen(new List<string> { it.Id });
        }

        /// <summary>(1.79.4) The ids of the tiles of the site kept on the PC (none: an empty list).</summary>
        static List<string> NewsIdsNow()
        {
            try { return SiteNews.CachedIds(SettingsDialog.Version, DateTime.Today); }
            catch { return new List<string>(); }
        }

        /// <summary>(1.79.4) These tiles count as shown on this PC.</summary>
        static void MarkNewsSeen(List<string> ids)
        {
            try
            {
                var s = Settings.Load();
                var seen = SiteNews.MarkSeen(ids, s.NewsSeen);
                if (s.NewsSeen != null && seen.SequenceEqual(s.NewsSeen)) return;
                s.NewsSeen = seen;
                s.Save();
            }
            catch (Exception ex) { AppLog.Write("site news: seen not kept: " + ex.Message); }
        }

        /// <summary>A little after the start, in the background: news.json read again (with «Controlla automaticamente gli
        /// aggiornamenti» on); when the tiles changed and the start box is open, it is drawn again. (1.79.4) A tile never
        /// shown arrived with it and the library is still on the tab the start opened: its Home, as at the start (a
        /// tab chosen in the meantime is left alone: the Home at the next start).</summary>
        void StartSiteNews()
        {
            bool check = Settings.Load().UpdateCheck;
            _ = Task.Run(async () =>
            {
                await Task.Delay(TimeSpan.FromSeconds(10));
                // (1.79.4) a tile «in primo piano»: also from the file already on the PC (updates not checked, offline)
                bool changed = check && await SiteNews.Refresh(SettingsDialog.Version, DateTime.Today);
                await Dispatcher.InvokeAsync(async () => await OpenFeaturedNews()).Task.Unwrap();
                if (!changed) return;
                await Dispatcher.InvokeAsync(() =>
                {
                    var ids = NewsIdsNow();
                    var fresh = SiteNews.Unseen(ids, Settings.Load().NewsSeen);
                    if (fresh.Count > 0 && (_libraryTab == "story" || _libraryTab == _libraryStartTab))
                    {
                        AppLog.Write("site news: new tile " + string.Join(", ", fresh) + " - the library on its Home");
                        if (_libraryTab != "story") { _libraryTab = "story"; _libraryNewsStart = true; }
                        if (_libraryCollapsed) SetLibraryCollapsed(false, save: false);
                        MarkNewsSeen(ids);
                        RenderLibrary();
                    }
                    else if (_libraryTab == "story") RenderLibrary();
                });
            });
        }
    }
}
