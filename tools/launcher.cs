// Relight.exe: holds the whole program. The first start unpacks it to %LOCALAPPDATA%\Relight, later starts are direct.
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
[assembly: AssemblyTitle("@NAME@")]
[assembly: AssemblyProduct("@NAME@")]
[assembly: AssemblyVersion("@NUMBER@.0")]
static class Launcher {
    const string Version = "@VERSION@", Name = "@NAME@";
    [STAThread] static void Main() {
        Application.EnableVisualStyles();
        string root = Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA") ?? Path.GetTempPath(), Name), here = Path.Combine(root, Version);
        bool first; Process started = null;
        using (new Mutex(true, Name + "-" + Version, out first)) {
            if (!first) return;      // double-clicked again while unpacking
            try {
                if (!Directory.Exists(here)) Unpack(root, here);
                var p = new ProcessStartInfo(Path.Combine(here, @"python\pythonw.exe"), "\"" + Path.Combine(here, @"app\window.py") + "\"");
                p.UseShellExecute = false; p.EnvironmentVariables["RELIGHT_EXE"] = Application.ExecutablePath; p.EnvironmentVariables["RELIGHT_NAME"] = Name; started = Process.Start(p);
            } catch (Exception e) { MessageBox.Show(Name + " could not start.\n\n" + e.Message, Name, MessageBoxButtons.OK, MessageBoxIcon.Error); }
        }
        if (started == null || !started.WaitForExit(10000) || started.ExitCode == 0) return;
        // stopped at once: start again and read the error, to be able to show it
        var q = new ProcessStartInfo(Path.Combine(here, @"python\python.exe"), started.StartInfo.Arguments) { UseShellExecute = false, CreateNoWindow = true, RedirectStandardError = true };
        using (var d = Process.Start(q)) { string s = d.StandardError.ReadToEnd(); if (s != "") MessageBox.Show("Relight stopped. Please send a screenshot of this message.\n\n" + (s.Length > 1500 ? s.Substring(s.Length - 1500) : s), Name, MessageBoxButtons.OK, MessageBoxIcon.Error); }
    }
    static void Unpack(string root, string here) {
        Exception error = null; string tmp = here + ".tmp";
        using (var f = new Form { Text = Name, ClientSize = new Size(380, 96), FormBorderStyle = FormBorderStyle.FixedDialog, StartPosition = FormStartPosition.CenterScreen, MaximizeBox = false, MinimizeBox = false, ControlBox = false, BackColor = Color.FromArgb(34, 34, 36), ForeColor = Color.FromArgb(242, 242, 242), Font = new Font("Segoe UI", 10), Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath) }) {
            var bar = new ProgressBar { Bounds = new Rectangle(20, 54, 340, 14), Maximum = 1000 };
            f.Controls.Add(new Label { Text = "Preparing " + Name + ", first start only...", Bounds = new Rectangle(18, 18, 350, 26) }); f.Controls.Add(bar);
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
                                int v = ++i * 1000 / n; f.BeginInvoke((Action)delegate { bar.Value = v; });
                            }
                        }
                        Directory.Move(tmp, here);
                        foreach (var v in Directory.GetDirectories(root))      // older versions; one that is still open stays
                            if (v != here && System.Text.RegularExpressions.Regex.IsMatch(Path.GetFileName(v), "^[0-9a-f]{12}$")) try { Directory.Move(v, v + ".tmp"); Directory.Delete(v + ".tmp", true); } catch (IOException) { } catch (UnauthorizedAccessException) { }
                    } catch (Exception e) { error = e; }
                    f.BeginInvoke((Action)f.Close);
                }).Start();
            };
            Application.Run(f);
        }
        if (error != null) throw error;
    }
}
