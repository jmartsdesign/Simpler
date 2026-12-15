using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;

namespace Simpler
{
    /// <summary>
    /// Height of the bottom library in whole rows of tiles (1, 2 or 3): dragging its top edge clicks from one row count
    /// to the next, so a row is never cut in half. Double click on the edge: next row count.
    /// (1.79.4) It can be folded to the row of its menus (▾ at the left of the menus; a menu chosen opens it again), and it
    /// opens on the last tab used - the story only the first time (or when that tab no longer exists).
    /// </summary>
    public sealed partial class MainWindow
    {
        const double TileRow = 138;          // tile height 130 + margin 4 + 4
        const int MaxLibraryRows = 3;
        Grid? _center;
        int _libraryRows = 1;
        bool _libraryCollapsed;
        Button? _libraryFold;
        FrameworkElement? _libraryResizer, _libraryCrumbRow;
        string _savedLibraryTab = "";
        bool _libraryNewsStart;              // (1.79.4) the library is on its Home for a new tile of the site
        string _libraryStartTab = "";        // (1.79.4) the tab the start opened (the news read a little later: still there, the Home)

        static bool LibraryTabExists(string id) => id == "story" || LibraryMenus.Any(m => m.id == id);

        /// <summary>The tab to open at the start: the last one used, if it still exists, else the story.</summary>
        static string StartLibraryTab(string? saved) => !string.IsNullOrEmpty(saved) && LibraryTabExists(saved!) ? saved! : "story";

        /// <summary>The tab shown is kept for the next start (not the search: its results are of the moment).</summary>
        void RememberLibraryTab()
        {
            // (1.79.4) the Home opened at the start for a new tile of the site is not a choice of the user: the tab
            // chosen before stays the one of the next start, until another tab is chosen
            if (_libraryNewsStart && _libraryTab == "story") return;
            _libraryNewsStart = false;
            if (_libraryTab == _savedLibraryTab || _libraryTab == "search" || !LibraryTabExists(_libraryTab)) return;
            _savedLibraryTab = _libraryTab;
            var s = Settings.Load();
            s.LibraryTab = _libraryTab;
            s.Save();
        }

        /// <summary>Folds the library to the row of its menus (on) or opens it again with its rows of tiles.</summary>
        void SetLibraryCollapsed(bool on, bool save = true)
        {
            _libraryCollapsed = on;
            var vis = on ? Visibility.Collapsed : Visibility.Visible;
            if (_libraryScroller != null) _libraryScroller.Visibility = vis;
            if (_libraryCrumbRow != null) _libraryCrumbRow.Visibility = vis;
            if (_libraryResizer != null) _libraryResizer.Visibility = vis;
            if (_libraryFold != null)
            {
                _libraryFold.Content = on ? "▴" : "▾";
                _libraryFold.ToolTip = on ? L.T("Apri la libreria") : L.T("Chiudi la libreria: restano solo i menu");
            }
            if (!on) SetLibraryRows(_libraryRows, save: false);     // (opened again: the 3D view still keeps its 200 px)
            if (!save) return;
            var s = Settings.Load();
            s.LibraryCollapsed = on;
            s.Save();
        }

        /// <summary>(1.79.4) The search box as wide as the room the menus leave on their row (at least 160 px), to the right
        /// edge: again when the library changes width (the side panels, the window) or the menus change (their labels,
        /// the button of the animated models shown or not).</summary>
        void HookLibrarySearchFit(FrameworkElement row, FrameworkElement tabs, FrameworkElement? extra)
        {
            void Fit()
            {
                if (row.ActualWidth <= 0) return;
                tabs.Measure(new Size(double.PositiveInfinity, double.PositiveInfinity));
                var ex = extra != null && extra.Visibility == Visibility.Visible
                    ? (double.IsNaN(extra.Width) ? extra.ActualWidth : extra.Width) + extra.Margin.Left + extra.Margin.Right : 0;
                var w = Math.Floor(row.ActualWidth - tabs.DesiredSize.Width - ex - _librarySearch.Margin.Left - _librarySearch.Margin.Right - 2);
                w = Math.Max(160, w);
                if (double.IsNaN(_librarySearch.Width) || Math.Abs(_librarySearch.Width - w) > 0.5) _librarySearch.Width = w;
            }
            row.SizeChanged += (_, __) => Fit();
            tabs.SizeChanged += (_, __) => Fit();
            if (extra != null) extra.IsVisibleChanged += (_, __) => Fit();
        }

        Button LibraryFoldButton()
        {
            var b = Theme.Button("▾", Theme.Kind.Ghost);
            b.MinHeight = 30;
            b.MinWidth = 30;
            b.Padding = new Thickness(6, 0, 6, 0);
            b.Margin = new Thickness(0, 0, 8, 0);
            b.ToolTip = L.T("Chiudi la libreria: restano solo i menu");
            b.Click += (_, __) => SetLibraryCollapsed(!_libraryCollapsed);
            _libraryFold = b;
            return b;
        }

        void SetLibraryRows(int rows, bool save = true)
        {
            rows = Math.Clamp(rows, 1, MaxLibraryRows);
            // keep at least 200 px of 3D view on small screens
            if (_center != null && _center.ActualHeight > 0)
                while (rows > 1 && _center.ActualHeight - (rows * TileRow + 128) < 200) rows--;   // (+38: the row of the folder path)
            _libraryRows = rows;
            _libraryTiles.Height = rows * TileRow;
            if (!save) return;
            var s = Settings.Load();
            s.LibraryRows = rows;
            s.Save();
        }

        FrameworkElement LibraryResizer()
        {
            var bar = new Border
            {
                Height = 6, Background = Theme.B(Theme.Line), Cursor = Cursors.SizeNS,
                ToolTip = L.T("Trascina in alto o in basso: la libreria passa a 1, 2 o 3 righe · doppio clic: riga successiva"),
            };
            _libraryResizer = bar;
            double startY = 0;
            int startRows = 1;
            bool dragging = false;
            bar.MouseEnter += (_, __) => bar.Background = Theme.B(Theme.Accent);
            bar.MouseLeave += (_, __) => { if (!dragging) bar.Background = Theme.B(Theme.Line); };
            bar.MouseLeftButtonDown += (_, e) =>
            {
                if (e.ClickCount == 2)
                {
                    SetLibraryRows(_libraryRows % MaxLibraryRows + 1);
                    e.Handled = true;
                    return;
                }
                dragging = true;
                startY = e.GetPosition(this).Y;
                startRows = _libraryRows;
                bar.CaptureMouse();
                e.Handled = true;
            };
            bar.MouseMove += (_, e) =>
            {
                if (!dragging) return;
                // up = more rows; the next row clicks in after a third of its height
                var dy = startY - e.GetPosition(this).Y;
                var rows = startRows + (int)Math.Round(dy / TileRow + (dy > 0 ? 0.17 : -0.17));
                rows = Math.Clamp(rows, 1, MaxLibraryRows);
                if (rows != _libraryRows) SetLibraryRows(rows, save: false);
            };
            bar.MouseLeftButtonUp += (_, __) =>
            {
                if (!dragging) return;
                dragging = false;
                bar.ReleaseMouseCapture();
                bar.Background = Theme.B(bar.IsMouseOver ? Theme.Accent : Theme.Line);
                SetLibraryRows(_libraryRows);      // saved
            };
            bar.LostMouseCapture += (_, __) => { if (dragging) { dragging = false; bar.Background = Theme.B(Theme.Line); } };
            return bar;
        }
    }
}
