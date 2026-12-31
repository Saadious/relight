// Relight.exe: holds the whole program. The first start unpacks it to %LOCALAPPDATA%\Relight, later starts are direct.
using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;
[assembly: AssemblyTitle("@NAME@")]
[assembly: AssemblyProduct("@NAME@")]
[assembly: AssemblyVersion("@NUMBER@.0")]
static class Launcher {
    const string Version = "@VERSION@", Name = "@NAME@";
    static Process started;
    static Process Launch(string here) {
        string current = Path.Combine(here, "current.txt"), app = File.Exists(current) ? File.ReadAllText(current).Trim() : "app";      // written by a light update, see app/update.py
        if (!File.Exists(Path.Combine(here, app, "window.py"))) app = "app";
        var p = new ProcessStartInfo(Path.Combine(here, @"python\pythonw.exe"), "\"" + Path.Combine(here, app, "window.py") + "\"") { UseShellExecute = false };
        p.EnvironmentVariables["RELIGHT_EXE"] = Application.ExecutablePath; p.EnvironmentVariables["RELIGHT_NAME"] = Name; return Process.Start(p);
    }
    [STAThread] static void Main() {
        Application.EnableVisualStyles();
        string root = Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA") ?? Path.GetTempPath(), Name), here = Path.Combine(root, Version);
        bool first;
        using (new Mutex(true, Name + "-" + Version, out first)) {
            if (!first) return;      // double-clicked again while unpacking
            try {
                if (Directory.Exists(here)) started = Launch(here); else Unpack(root, here);
            } catch (Exception e) { MessageBox.Show(Name + " could not start.\n\n" + e.Message, Name, MessageBoxButtons.OK, MessageBoxIcon.Error); }
        }
        if (!Failed()) return;
        string light = Path.Combine(here, "current.txt");
        if (File.Exists(light)) {      // a light update that does not start: back to the version of this exe
            File.Delete(light); started = Launch(here); if (!Failed()) return;
        }
        // stopped at once: start again and read the error, to be able to show it
        var q = new ProcessStartInfo(Path.Combine(here, @"python\python.exe"), started.StartInfo.Arguments) { UseShellExecute = false, CreateNoWindow = true, RedirectStandardError = true };
        using (var d = Process.Start(q)) { string s = d.StandardError.ReadToEnd(); if (s != "") MessageBox.Show("Relight stopped. Please send a screenshot of this message.\n\n" + (s.Length > 1500 ? s.Substring(s.Length - 1500) : s), Name, MessageBoxButtons.OK, MessageBoxIcon.Error); }
    }
    static bool Failed() { return started != null && started.WaitForExit(10000) && started.ExitCode != 0; }
    static void Unpack(string root, string here) {
        Exception error = null; string tmp = here + ".tmp";
        using (var f = new Splash()) {
            f.Shown += delegate {
                new Thread(delegate() {
                    try {
                        if (Directory.Exists(tmp)) Directory.Delete(tmp, true);      // left over from an interrupted start
                        using (var z = new ZipArchive(Assembly.GetExecutingAssembly().GetManifestResourceStream("relight.zip"))) {
                            int i = 0, n = z.Entries.Count;
                            foreach (var e in z.Entries) {
                                string c = Path.Combine(tmp, e.FullName.Substring("Relight/".Length).Replace('/', '\\'));
                                if (e.FullName.EndsWith("/")) Directory.CreateDirectory(c);
                                else { Directory.CreateDirectory(Path.GetDirectoryName(c)); e.ExtractToFile(c, true); }
                                f.Percent = ++i * 100 / n;
                            }
                        }
                        Directory.Move(tmp, here);
                        foreach (var v in Directory.GetDirectories(root))      // older versions; one that is still open stays
                            if (v != here && System.Text.RegularExpressions.Regex.IsMatch(Path.GetFileName(v), "^[0-9a-f]{12}$")) try { Directory.Move(v, v + ".tmp"); Directory.Delete(v + ".tmp", true); } catch (IOException) { } catch (UnauthorizedAccessException) { }
                        started = Launch(here);
                        for (int i = 0; i < 150 && !started.HasExited && started.MainWindowHandle == IntPtr.Zero; i++) { Thread.Sleep(100); started.Refresh(); }      // stay until the real window is there
                    } catch (Exception e) { error = e; }
                    f.BeginInvoke((Action)f.Close);
                }).Start();
            };
            Application.Run(f);
        }
        if (error != null) throw error;
    }

    // First start: the ball of the logo, lit by a light that travels around it
    class Splash : Form {
        public volatile int Percent;
        readonly PrivateFontCollection fonts = new PrivateFontCollection(); readonly Font big, small; readonly Stopwatch clock = Stopwatch.StartNew(); readonly float z;
        [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h, int a, ref int v, int size);
        public Splash() {
            foreach (var n in new[] { "Regular", "SemiBold" }) using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(n)) {
                var b = new byte[s.Length]; s.Read(b, 0, b.Length); IntPtr p = Marshal.AllocCoTaskMem(b.Length); Marshal.Copy(b, 0, p, b.Length); fonts.AddMemoryFont(p, b.Length);      // must stay in memory as long as the font is used
            }
            using (var g = Graphics.FromHwnd(IntPtr.Zero)) z = g.DpiX / 96;      // of the screen: CreateGraphics would create the window before it is told to be centered
            var bold = fonts.Families[0]; var plain = fonts.Families[0]; foreach (var q in fonts.Families) if (q.Name.EndsWith("SemiBold")) bold = q; else plain = q;
            big = new Font(bold, 18 * z, GraphicsUnit.Pixel); small = new Font(plain, 13.5f * z, GraphicsUnit.Pixel);
            Text = Name = Launcher.Name; ClientSize = new Size((int)(460 * z), (int)(250 * z)); FormBorderStyle = FormBorderStyle.None; StartPosition = FormStartPosition.CenterScreen; BackColor = Color.FromArgb(59, 59, 59); DoubleBuffered = true; Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            var t = new System.Windows.Forms.Timer { Interval = 25 }; t.Tick += delegate { Invalidate(); }; t.Start();
        }
        protected override void OnHandleCreated(EventArgs e) { base.OnHandleCreated(e); int round = 2; try { DwmSetWindowAttribute(Handle, 33, ref round, 4); } catch (DllNotFoundException) { } }      // rounded corners on Windows 11
        protected override void OnPaint(PaintEventArgs e) {
            var g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias; g.TextRenderingHint = TextRenderingHint.AntiAlias;
            float cx = ClientSize.Width / 2f, cy = 88 * z, r = 41 * z, b = 26 * z; float a = (float)(clock.Elapsed.TotalSeconds * 225 % 360) - 90; double w = a * Math.PI / 180; Color key = Color.FromArgb(255, 164, 92);
            var ball = new RectangleF(cx - b, cy - b, 2 * b, 2 * b);
            using (var l = new LinearGradientBrush(new RectangleF(cx - b - 1, cy - b - 1, 2 * b + 2, 2 * b + 2), Color.Black, key, a)) { l.InterpolationColors = new ColorBlend { Colors = new[] { Color.FromArgb(84, 112, 214), Color.FromArgb(29, 28, 32), key, key }, Positions = new[] { 0f, .42f, .84f, 1f } }; g.FillEllipse(l, ball); }
            using (var p = new Pen(Color.FromArgb(106, 106, 106), 2.6f * z)) g.DrawEllipse(p, cx - r, cy - r, 2 * r, 2 * r);
            for (int j = 0; j < 60; j++) using (var p = new Pen(Color.FromArgb((int)(255 * Math.Pow(1 - j / 60.0, 1.4)), key), 2.6f * z)) g.DrawArc(p, cx - r, cy - r, 2 * r, 2 * r, a - 2.2f * j - 2.4f, 2.4f);
            float x = cx + r * (float)Math.Cos(w), y = cy + r * (float)Math.Sin(w); g.FillEllipse(Brushes.White, x - 6 * z, y - 6 * z, 12 * z, 12 * z); using (var q = new SolidBrush(key)) g.FillEllipse(q, x - 4 * z, y - 4 * z, 8 * z, 8 * z);
            using (var c = new StringFormat { Alignment = StringAlignment.Center }) using (var t = new SolidBrush(Color.FromArgb(243, 243, 243))) using (var s = new SolidBrush(Color.FromArgb(188, 188, 188))) {
                g.DrawString(Percent < 100 ? "Preparing " + Launcher.Name : "Opening " + Launcher.Name, big, t, cx, 156 * z, c); g.DrawString(Percent < 100 ? "Only the first time, " + Percent + " %" : "Almost there", small, s, cx, 188 * z, c);
            }
        }
    }
}
