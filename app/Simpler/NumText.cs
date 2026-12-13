using System;
using System.Globalization;

namespace Simpler
{
    /// <summary>(1.88.182) How a number is written in the box of a slider, and the size of the letters that lets it be
    /// read whole. Without WPF: tools/numtext_check builds it on its own.</summary>
    public static class NumText
    {
        /// <summary>Width of a character of the box font (Cascadia Mono, Consolas), in ems.</summary>
        public const double CharEm = 0.6;

        /// <summary>The value in the format of the slider; a value too small for it is not written «0» or «-0» (the
        /// offset of a texture of -0.00004 looked like none), and a zero is never «-0».</summary>
        public static string Format(double v, string format, IFormatProvider? culture = null)
        {
            culture ??= CultureInfo.CurrentCulture;
            var s = v.ToString(format, culture);
            if (!double.TryParse(s, NumberStyles.Float, culture, out var back) || back != 0) return s;
            if (Math.Abs(v) < 1e-6) return 0.0.ToString(format, culture);
            // two significant figures, at most ten decimals
            int dec = Math.Clamp((int)Math.Ceiling(-Math.Log10(Math.Abs(v))) + 1, 1, 10);
            return v.ToString("0." + new string('0', dec), culture).TrimEnd('0');
        }

        /// <summary>The font size at which the text fits in a box with this room for it (min px); full size when it fits.
        /// («-0,0046» in the 62 px box of «Sposta Y» was shown «-0,004»: its last figure cut away.)</summary>
        public static double FitSize(string text, double room, double size = 12.5, double min = 9)
        {
            if (string.IsNullOrEmpty(text) || text.Length * CharEm * size <= room) return size;
            return Math.Max(min, Math.Floor(room / (text.Length * CharEm) * 10) / 10);
        }
    }
}
