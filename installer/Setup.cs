// Clipo PDF installer / uninstaller. Built by build.bat (embeds app.zip — the PyInstaller output).
// ClipoPDF-Setup.exe            — setup wizard
// ClipoPDF-Setup.exe /S         — silent install with default options
// uninstall.exe /uninstall [/S] — uninstall (registered in Settings → Apps)
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Media.Effects;
using System.Windows.Media.Imaging;
using Microsoft.Win32;

[assembly: AssemblyTitle("Clipo PDF Setup")]
[assembly: AssemblyProduct("Clipo PDF")]
[assembly: AssemblyCopyright("© 2026 kentaai. MIT License")]
[assembly: AssemblyVersion("1.1.0.0")]
[assembly: AssemblyFileVersion("1.1.0.0")]

namespace ClipoPdfSetup
{
    static class L
    {
        static readonly int Idx = DetectIdx();
        static int DetectIdx()
        {
            string c = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName;
            return c == "ru" || c == "kk" ? 1 : c == "zh" ? 2 : 0;
        }
        static readonly Dictionary<string, string[]> T = new Dictionary<string, string[]>
        {
            { "w_install", new[] { "Clipo PDF Setup", "Установка Clipo PDF", "Clipo PDF 安装程序" } },
            { "w_uninstall", new[] { "Uninstall Clipo PDF", "Удаление Clipo PDF", "卸载 Clipo PDF" } },
            { "title_install", new[] { "Install Clipo PDF", "Установка Clipo PDF", "安装 Clipo PDF" } },
            { "title_update", new[] { "Update Clipo PDF", "Обновление Clipo PDF", "更新 Clipo PDF" } },
            { "sub", new[] { "Every PDF tool, offline  ·  version {0}", "Все инструменты для PDF без интернета  ·  версия {0}", "离线 PDF 工具箱  ·  版本 {0}" } },
            { "license", new[] { "License agreement", "Лицензионное соглашение", "许可协议" } },
            { "accept", new[] { "I accept the license terms", "Я принимаю условия лицензии", "我接受许可条款" } },
            { "options", new[] { "Options", "Параметры", "选项" } },
            { "startmenu", new[] { "Start menu shortcut", "Ярлык в меню «Пуск»", "“开始”菜单快捷方式" } },
            { "desktop", new[] { "Desktop shortcut", "Ярлык на рабочем столе", "桌面快捷方式" } },
            { "context", new[] { "“Open in Clipo PDF” in the right-click menu", "«Открыть в Clipo PDF» в контекстном меню", "右键菜单中的“在 Clipo PDF 中打开”" } },
            { "context_sub", new[] { "For PDF, Word, Excel, PowerPoint and image files", "Для PDF, Word, Excel, PowerPoint и картинок", "适用于 PDF、Word、Excel、PowerPoint 和图片文件" } },
            { "folder", new[] { "Folder: {0}", "Папка: {0}", "文件夹：{0}" } },
            { "cancel", new[] { "Cancel", "Отмена", "取消" } },
            { "install", new[] { "Install", "Установить", "安装" } },
            { "update", new[] { "Update", "Обновить", "更新" } },
            { "installing", new[] { "Installing Clipo PDF…", "Устанавливаю Clipo PDF…", "正在安装 Clipo PDF…" } },
            { "updating", new[] { "Updating Clipo PDF…", "Обновляю Clipo PDF…", "正在更新 Clipo PDF…" } },
            { "preparing", new[] { "Preparing…", "Подготовка…", "准备中…" } },
            { "st_stop", new[] { "Closing Clipo PDF…", "Закрываю Clipo PDF…", "正在关闭 Clipo PDF…" } },
            { "st_copy", new[] { "Copying files… {0}%", "Копирую файлы… {0}%", "正在复制文件… {0}%" } },
            { "st_lnk", new[] { "Creating shortcuts…", "Создаю ярлыки…", "正在创建快捷方式…" } },
            { "st_reg", new[] { "Registering in Apps…", "Регистрирую в «Приложениях»…", "正在注册到“应用”…" } },
            { "st_done", new[] { "Done", "Готово", "完成" } },
            { "st_files", new[] { "Removing files…", "Удаляю файлы…", "正在删除文件…" } },
            { "done_t", new[] { "Clipo PDF is installed", "Clipo PDF установлен", "Clipo PDF 已安装" } },
            { "done_s", new[] { "Find it in the Start menu or on the desktop. You can also right-click a PDF and choose “Open in Clipo PDF”.\n\nYou can uninstall it in Settings → Apps.",
                "Ищите его в меню «Пуск» или на рабочем столе. Можно также щёлкнуть PDF правой кнопкой и выбрать «Открыть в Clipo PDF».\n\nУдалить программу можно в «Параметры → Приложения».",
                "可在“开始”菜单或桌面找到它，也可以右键单击 PDF 并选择“在 Clipo PDF 中打开”。\n\n可在“设置 → 应用”中卸载。" } },
            { "run_now", new[] { "Launch Clipo PDF now", "Запустить Clipo PDF сейчас", "立即启动 Clipo PDF" } },
            { "finish", new[] { "Finish", "Готово", "完成" } },
            { "err_install", new[] { "Installation failed", "Не получилось установить", "安装失败" } },
            { "close", new[] { "Close", "Закрыть", "关闭" } },
            { "un_sub", new[] { "version {0}", "версия {0}", "版本 {0}" } },
            { "un_text", new[] { "Clipo PDF will be removed from this computer together with its shortcuts and menu entries.", "Clipo PDF будет удалён с этого компьютера вместе с ярлыками и пунктами меню.", "Clipo PDF 及其快捷方式和菜单项将从此电脑中删除。" } },
            { "un_data", new[] { "Also delete settings and saved signatures", "Удалить также настройки и сохранённые подписи", "同时删除设置和已保存的签名" } },
            { "un_data_sub", new[] { "Folder {0}", "Папка {0}", "文件夹 {0}" } },
            { "uninstall", new[] { "Uninstall", "Удалить", "卸载" } },
            { "uninstalling", new[] { "Uninstalling Clipo PDF…", "Удаляю Clipo PDF…", "正在卸载 Clipo PDF…" } },
            { "un_done", new[] { "Clipo PDF has been uninstalled", "Clipo PDF удалён", "Clipo PDF 已卸载" } },
            { "err_un", new[] { "Uninstall failed", "Не получилось удалить", "卸载失败" } },
            { "menu", new[] { "Open in Clipo PDF", "Открыть в Clipo PDF", "在 Clipo PDF 中打开" } },
            { "lnk_desc", new[] { "Every PDF tool, offline", "Все инструменты для PDF без интернета", "离线 PDF 工具箱" } },
        };
        public static string S(string k) { string[] v; return T.TryGetValue(k, out v) ? (v[Idx] ?? v[0]) : k; }
        public static string F(string k, params object[] a) { return string.Format(S(k), a); }
    }

    static class Info
    {
        public const string Version = "1.1.0";
        public static readonly string Dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "Clipo PDF");
        public static string Exe { get { return Path.Combine(Dir, "ClipoPDF.exe"); } }
        public static string Uninst { get { return Path.Combine(Dir, "uninstall.exe"); } }
        public static readonly string DataDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "Clipo PDF");
        public static string StartLnk { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), "Clipo PDF.lnk"); } }
        public static string DesktopLnk { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "Clipo PDF.lnk"); } }
        public const string UninstKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\ClipoPDF";
        public static readonly string[] MenuExt = { ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".jpg", ".jpeg", ".png", ".html", ".htm" };
    }

    [ComImport, Guid("00021401-0000-0000-C000-000000000046")] class ShellLink { }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
    interface IShellLinkW
    {
        void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder f, int cch, IntPtr pfd, uint flags);
        void GetIDList(out IntPtr ppidl);
        void SetIDList(IntPtr pidl);
        void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int cch);
        void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string s);
        void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int cch);
        void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string s);
        void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int cch);
        void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string s);
        void GetHotkey(out short k);
        void SetHotkey(short k);
        void GetShowCmd(out int c);
        void SetShowCmd(int c);
        void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int cch, out int i);
        void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string s, int i);
        void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string s, uint r);
        void Resolve(IntPtr hwnd, uint flags);
        void SetPath([MarshalAs(UnmanagedType.LPWStr)] string s);
    }

    static class Shortcut
    {
        public static void Create(string lnk, string target, string desc)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(lnk));
            var link = (IShellLinkW)new ShellLink();
            link.SetPath(target);
            link.SetWorkingDirectory(Path.GetDirectoryName(target));
            link.SetDescription(desc);
            link.SetIconLocation(target, 0);
            ((IPersistFile)link).Save(lnk, false);
            Marshal.ReleaseComObject(link);
        }
    }

    class Options { public bool StartMenu = true, Desktop = true, ContextMenu = true; }

    static class Engine
    {
        public static Stream Res(string name) { return Assembly.GetExecutingAssembly().GetManifestResourceStream(name); }
        public static string ReadLicense()
        {
            using (var s = Res("LICENSE.txt"))
            using (var r = new StreamReader(s, Encoding.UTF8)) return r.ReadToEnd();
        }
        public static bool IsInstalled { get { return File.Exists(Info.Exe); } }

        static void KillApp()
        {
            foreach (var p in Process.GetProcessesByName("ClipoPDF"))
            {
                try { p.Kill(); p.WaitForExit(5000); } catch { }
            }
        }

        static void DeleteFile(string p) { try { if (File.Exists(p)) File.Delete(p); } catch { } }

        public static void Install(Options o, Action<string> say)
        {
            say(L.S("st_stop"));
            KillApp();
            Thread.Sleep(300);
            // replace the program folder completely (keeps user data, which lives in %APPDATA%)
            string self = Assembly.GetExecutingAssembly().Location;
            bool runningFromDir = self.StartsWith(Info.Dir, StringComparison.OrdinalIgnoreCase);
            if (Directory.Exists(Info.Dir))
                foreach (var entry in Directory.GetFileSystemEntries(Info.Dir))
                {
                    if (runningFromDir && string.Equals(entry, self, StringComparison.OrdinalIgnoreCase)) continue;
                    try { if (Directory.Exists(entry)) Directory.Delete(entry, true); else File.Delete(entry); } catch { }
                }
            Directory.CreateDirectory(Info.Dir);
            using (var s = Res("app.zip"))
            using (var zip = new ZipArchive(s, ZipArchiveMode.Read))
            {
                int n = zip.Entries.Count, k = 0, last = -1;
                foreach (var e in zip.Entries)
                {
                    string dest = Path.GetFullPath(Path.Combine(Info.Dir, e.FullName));
                    if (!dest.StartsWith(Info.Dir, StringComparison.OrdinalIgnoreCase)) continue;
                    if (e.FullName.EndsWith("/")) Directory.CreateDirectory(dest);
                    else
                    {
                        Directory.CreateDirectory(Path.GetDirectoryName(dest));
                        e.ExtractToFile(dest, true);
                    }
                    int pct = (int)(++k * 100L / n);
                    if (pct != last) { say(L.F("st_copy", pct)); last = pct; }
                }
            }
            // a small separate uninstaller is embedded; fall back to copying ourselves
            using (var u = Res("uninstall.exe"))
            {
                if (u != null) { if (!runningFromDir) using (var f = File.Create(Info.Uninst)) u.CopyTo(f); }
                else if (!runningFromDir) File.Copy(self, Info.Uninst, true);
            }

            say(L.S("st_lnk"));
            if (o.StartMenu) Shortcut.Create(Info.StartLnk, Info.Exe, L.S("lnk_desc")); else DeleteFile(Info.StartLnk);
            if (o.Desktop) Shortcut.Create(Info.DesktopLnk, Info.Exe, L.S("lnk_desc")); else DeleteFile(Info.DesktopLnk);
            SetContextMenu(o.ContextMenu);

            say(L.S("st_reg"));
            long size = 0;
            foreach (var f in new DirectoryInfo(Info.Dir).GetFiles("*", SearchOption.AllDirectories)) size += f.Length;
            using (var k = Registry.CurrentUser.CreateSubKey(Info.UninstKey))
            {
                k.SetValue("DisplayName", "Clipo PDF");
                k.SetValue("DisplayVersion", Info.Version);
                k.SetValue("Publisher", "kentaai");
                k.SetValue("DisplayIcon", Info.Exe + ",0");
                k.SetValue("InstallLocation", Info.Dir);
                k.SetValue("URLInfoAbout", "https://github.com/kentaai/clipo-pdf");
                k.SetValue("UninstallString", "\"" + Info.Uninst + "\" /uninstall");
                k.SetValue("QuietUninstallString", "\"" + Info.Uninst + "\" /uninstall /S");
                k.SetValue("InstallDate", DateTime.Now.ToString("yyyyMMdd"));
                k.SetValue("EstimatedSize", (int)(size / 1024), RegistryValueKind.DWord);
                k.SetValue("NoModify", 1, RegistryValueKind.DWord);
                k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
            }
            say(L.S("st_done"));
        }

        static void SetContextMenu(bool on)
        {
            foreach (var ext in Info.MenuExt)
            {
                string key = @"Software\Classes\SystemFileAssociations\" + ext + @"\shell\ClipoPDF";
                if (on)
                {
                    using (var k = Registry.CurrentUser.CreateSubKey(key))
                    {
                        k.SetValue("MUIVerb", L.S("menu"));
                        k.SetValue("Icon", "\"" + Info.Exe + "\",0");
                        using (var c = k.CreateSubKey("command")) c.SetValue("", "\"" + Info.Exe + "\" \"%1\"");
                    }
                }
                else Registry.CurrentUser.DeleteSubKeyTree(key, false);
            }
            using (var k = Registry.CurrentUser.CreateSubKey(@"Software\Classes\Applications\ClipoPDF.exe\shell\open\command"))
                k.SetValue("", "\"" + Info.Exe + "\" \"%1\"");
            using (var k = Registry.CurrentUser.CreateSubKey(@"Software\Classes\Applications\ClipoPDF.exe\SupportedTypes"))
                foreach (var ext in Info.MenuExt) k.SetValue(ext, "");
            SHChangeNotify(0x08000000, 0, IntPtr.Zero, IntPtr.Zero);
        }

        [DllImport("shell32.dll")] static extern void SHChangeNotify(int eventId, int flags, IntPtr a, IntPtr b);

        public static void Uninstall(bool deleteData, Action<string> say)
        {
            say(L.S("st_stop"));
            KillApp();
            DeleteFile(Info.StartLnk);
            DeleteFile(Info.DesktopLnk);
            foreach (var ext in Info.MenuExt)
                Registry.CurrentUser.DeleteSubKeyTree(@"Software\Classes\SystemFileAssociations\" + ext + @"\shell\ClipoPDF", false);
            Registry.CurrentUser.DeleteSubKeyTree(@"Software\Classes\Applications\ClipoPDF.exe", false);
            Registry.CurrentUser.DeleteSubKeyTree(Info.UninstKey, false);
            SHChangeNotify(0x08000000, 0, IntPtr.Zero, IntPtr.Zero);
            say(L.S("st_files"));
            string self = Assembly.GetExecutingAssembly().Location;
            if (Directory.Exists(Info.Dir))
                foreach (var entry in Directory.GetFileSystemEntries(Info.Dir))
                {
                    if (string.Equals(entry, self, StringComparison.OrdinalIgnoreCase)) continue;
                    try { if (Directory.Exists(entry)) Directory.Delete(entry, true); else File.Delete(entry); } catch { }
                }
            if (deleteData)
            {
                try { if (Directory.Exists(Info.DataDir)) Directory.Delete(Info.DataDir, true); } catch { }
            }
            say(L.S("st_done"));
        }

        // A running uninstall.exe cannot delete itself — remove it (and the now empty folder) after exit
        public static void FinishUninstall()
        {
            string self = Assembly.GetExecutingAssembly().Location;
            if (self.StartsWith(Info.Dir, StringComparison.OrdinalIgnoreCase))
            {
                string cmd = "/c ping 127.0.0.1 -n 3 >nul & del /f /q \"" + Info.Uninst + "\" & rmdir \"" + Info.Dir + "\"";
                Process.Start(new ProcessStartInfo("cmd.exe", cmd) { CreateNoWindow = true, UseShellExecute = false, WindowStyle = ProcessWindowStyle.Hidden });
            }
        }
    }

    class Check { public bool Value; public Action Changed; }

    class SetupWindow : Window
    {
        static SolidColorBrush B(string hex) { var b = new SolidColorBrush((Color)ColorConverter.ConvertFromString(hex)); b.Freeze(); return b; }
        static Color C(string hex) { return (Color)ColorConverter.ConvertFromString(hex); }
        static readonly Brush ShellBg = B("#FF17161E"), Stroke = B("#2EFFFFFF"), CardBg = B("#FF24232E"), KeyBg = B("#FF2B2A37"),
            Accent = B("#FF8B7FE8"), Fg1 = B("#FFEDEDF3"), Fg2 = B("#FFA3A2B4"), Fg3 = B("#FF6F6E82"), Danger = B("#FFE5485D"), Ok = B("#FF3DD68C");
        static readonly FontFamily Mdl2 = new FontFamily("Segoe MDL2 Assets");

        Border pageHost;
        TextBlock headTitle, headSub;
        bool busy;

        public SetupWindow(bool uninstall)
        {
            Title = L.S(uninstall ? "w_uninstall" : "w_install");
            Width = 520; Height = uninstall ? 420 : 640;
            WindowStyle = WindowStyle.None; AllowsTransparency = true; Background = Brushes.Transparent;
            ResizeMode = ResizeMode.NoResize; WindowStartupLocation = WindowStartupLocation.CenterScreen;
            FontFamily = new FontFamily("Segoe UI"); UseLayoutRounding = true;
            TextOptions.SetTextFormattingMode(this, TextFormattingMode.Display);
            try { Icon = BitmapFrame.Create(Engine.Res("icon.ico")); } catch { }
            Closing += (s, e) => { if (busy) e.Cancel = true; };

            var root = new Grid { Margin = new Thickness(16) };
            root.Children.Add(new Border { CornerRadius = new CornerRadius(16), Background = ShellBg,
                Effect = new DropShadowEffect { BlurRadius = 26, ShadowDepth = 6, Direction = 270, Opacity = 0.55, Color = Colors.Black } });
            var shell = new Border { CornerRadius = new CornerRadius(16), Background = ShellBg, BorderBrush = Stroke, BorderThickness = new Thickness(1), Padding = new Thickness(22, 18, 22, 20) };
            root.Children.Add(shell);
            var dock = new DockPanel();
            shell.Child = dock;

            var header = new DockPanel { Background = Brushes.Transparent, Margin = new Thickness(0, 0, 0, 16) };
            header.MouseLeftButtonDown += (s, e) => { try { DragMove(); } catch { } };
            DockPanel.SetDock(header, Dock.Top);
            var logo = new Image { Width = 44, Height = 44 };
            try { logo.Source = BitmapFrame.Create(Engine.Res("icon.png")); } catch { }
            DockPanel.SetDock(logo, Dock.Left);
            var close = new Border { Width = 32, Height = 32, CornerRadius = new CornerRadius(8), Background = Brushes.Transparent,
                Child = Glyph("", 11, Fg2), Cursor = Cursors.Hand, VerticalAlignment = VerticalAlignment.Top };
            close.MouseEnter += (s, e) => close.Background = B("#1CFFFFFF");
            close.MouseLeave += (s, e) => close.Background = Brushes.Transparent;
            close.MouseLeftButtonDown += (s, e) => e.Handled = true;
            close.MouseLeftButtonUp += (s, e) => { if (!busy) Close(); };
            DockPanel.SetDock(close, Dock.Right);
            var titles = new StackPanel { Margin = new Thickness(13, 0, 0, 0), VerticalAlignment = VerticalAlignment.Center };
            headTitle = new TextBlock { FontSize = 17, FontWeight = FontWeights.SemiBold, Foreground = Fg1 };
            headSub = new TextBlock { FontSize = 12, Foreground = Fg2, Margin = new Thickness(0, 2, 0, 0) };
            titles.Children.Add(headTitle); titles.Children.Add(headSub);
            header.Children.Add(logo); header.Children.Add(close); header.Children.Add(titles);
            dock.Children.Add(header);
            pageHost = new Border();
            dock.Children.Add(pageHost);
            Content = root;
            if (uninstall) ShowUninstall(); else ShowMain();
        }

        static TextBlock Glyph(string g, double size, Brush fg)
        {
            return new TextBlock { Text = g, FontFamily = Mdl2, FontSize = size, Foreground = fg, HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center };
        }
        static TextBlock Label(string t, double top)
        {
            return new TextBlock { Text = t.ToUpper(CultureInfo.CurrentUICulture), FontSize = 11, FontWeight = FontWeights.SemiBold, Foreground = Fg3, Margin = new Thickness(2, top, 0, 8) };
        }
        static Border Button(string text, bool primary, Action click, Brush color)
        {
            var b = new Border { CornerRadius = new CornerRadius(9), Padding = new Thickness(20, 8, 20, 9), Margin = new Thickness(8, 0, 0, 0), Cursor = Cursors.Hand,
                Background = primary ? (color ?? Accent) : KeyBg,
                Child = new TextBlock { Text = text, FontSize = 13, FontWeight = primary ? FontWeights.SemiBold : FontWeights.Normal, Foreground = primary ? Brushes.White : Fg1 } };
            b.MouseEnter += (s, e) => { if (b.IsEnabled) b.Opacity = 0.86; };
            b.MouseLeave += (s, e) => { if (b.IsEnabled) b.Opacity = 1; };
            b.MouseLeftButtonUp += (s, e) => { if (b.IsEnabled) click(); };
            return b;
        }
        static void SetEnabled(Border b, bool on) { b.IsEnabled = on; b.Opacity = on ? 1 : 0.4; }
        static FrameworkElement CheckRow(string title, string sub, bool initial, out Check chk)
        {
            var c = new Check { Value = initial };
            var box = new Border { Width = 20, Height = 20, CornerRadius = new CornerRadius(6), BorderThickness = new Thickness(1.5), VerticalAlignment = VerticalAlignment.Top, Margin = new Thickness(0, 1, 12, 0) };
            var mark = Glyph("", 11, Brushes.White);
            box.Child = mark;
            Action paint = () => { box.Background = c.Value ? Accent : Brushes.Transparent; box.BorderBrush = c.Value ? Accent : B("#FF4A4A58"); mark.Visibility = c.Value ? Visibility.Visible : Visibility.Hidden; };
            paint();
            var row = new DockPanel { Background = Brushes.Transparent, Cursor = Cursors.Hand, Margin = new Thickness(0, 0, 0, 11) };
            DockPanel.SetDock(box, Dock.Left); row.Children.Add(box);
            var sp = new StackPanel();
            sp.Children.Add(new TextBlock { Text = title, FontSize = 13.5, Foreground = Fg1 });
            if (sub != null) sp.Children.Add(new TextBlock { Text = sub, FontSize = 11.5, Foreground = Fg3, TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 2, 0, 0) });
            row.Children.Add(sp);
            row.MouseLeftButtonUp += (s, e) => { c.Value = !c.Value; paint(); if (c.Changed != null) c.Changed(); };
            chk = c;
            return row;
        }
        static DockPanel Footer(FrameworkElement left, params Border[] buttons)
        {
            var f = new DockPanel { Margin = new Thickness(0, 14, 0, 0) };
            DockPanel.SetDock(f, Dock.Bottom);
            var sp = new StackPanel { Orientation = Orientation.Horizontal };
            DockPanel.SetDock(sp, Dock.Right);
            foreach (var b in buttons) sp.Children.Add(b);
            f.Children.Add(sp);
            if (left != null) f.Children.Add(left);
            return f;
        }

        void ShowMain()
        {
            bool upgrade = Engine.IsInstalled;
            headTitle.Text = L.S(upgrade ? "title_update" : "title_install");
            headSub.Text = L.F("sub", Info.Version);
            var page = new DockPanel();
            var body = new StackPanel();
            body.Children.Add(Label(L.S("license"), 0));
            var licText = new TextBlock { Text = Engine.ReadLicense(), TextWrapping = TextWrapping.Wrap, FontSize = 11.5, Foreground = Fg2, Margin = new Thickness(14, 10, 10, 10) };
            body.Children.Add(new Border { Height = 150, CornerRadius = new CornerRadius(10), Background = CardBg, BorderBrush = B("#FF33333E"), BorderThickness = new Thickness(1),
                Child = new ScrollViewer { Content = licText, VerticalScrollBarVisibility = ScrollBarVisibility.Auto }, Margin = new Thickness(0, 0, 0, 12) });
            Check accept, start, desk, menu;
            body.Children.Add(CheckRow(L.S("accept"), null, upgrade, out accept));
            body.Children.Add(Label(L.S("options"), 8));
            body.Children.Add(CheckRow(L.S("startmenu"), null, true, out start));
            body.Children.Add(CheckRow(L.S("desktop"), null, true, out desk));
            body.Children.Add(CheckRow(L.S("context"), L.S("context_sub"), true, out menu));
            var path = new TextBlock { Text = L.F("folder", Info.Dir), FontSize = 11, Foreground = Fg3, VerticalAlignment = VerticalAlignment.Center, TextTrimming = TextTrimming.CharacterEllipsis, ToolTip = Info.Dir, Margin = new Thickness(2, 0, 8, 0) };
            Border installBtn = null;
            installBtn = Button(L.S(upgrade ? "update" : "install"), true, async () =>
            {
                var o = new Options { StartMenu = start.Value, Desktop = desk.Value, ContextMenu = menu.Value };
                TextBlock status = ShowProgress(L.S(upgrade ? "updating" : "installing"));
                busy = true;
                try
                {
                    await Task.Run(() => Engine.Install(o, s => Dispatcher.BeginInvoke(new Action(() => status.Text = s))));
                    busy = false;
                    ShowDone();
                }
                catch (Exception ex) { busy = false; ShowError(L.S("err_install"), ex.Message); }
            }, null);
            SetEnabled(installBtn, accept.Value);
            accept.Changed = () => SetEnabled(installBtn, accept.Value);
            page.Children.Add(Footer(path, Button(L.S("cancel"), false, Close, null), installBtn));
            page.Children.Add(body);
            pageHost.Child = page;
        }

        TextBlock ShowProgress(string title)
        {
            var sp = new StackPanel { VerticalAlignment = VerticalAlignment.Center, Margin = new Thickness(10, 0, 10, 40) };
            sp.Children.Add(new TextBlock { Text = title, FontSize = 18, FontWeight = FontWeights.SemiBold, Foreground = Fg1, HorizontalAlignment = HorizontalAlignment.Center });
            var status = new TextBlock { Text = L.S("preparing"), FontSize = 12.5, Foreground = Fg2, HorizontalAlignment = HorizontalAlignment.Center, TextAlignment = TextAlignment.Center, Margin = new Thickness(0, 8, 0, 22) };
            sp.Children.Add(status);
            var track = new Border { Height = 5, CornerRadius = new CornerRadius(3), Background = CardBg, ClipToBounds = true, Width = 320 };
            var tt = new TranslateTransform();
            track.Child = new Border { Width = 110, Height = 5, CornerRadius = new CornerRadius(3), HorizontalAlignment = HorizontalAlignment.Left,
                Background = new LinearGradientBrush(C("#FF7C6CFF"), C("#FF4FC3F7"), 0), RenderTransform = tt };
            sp.Children.Add(track);
            tt.BeginAnimation(TranslateTransform.XProperty, new DoubleAnimation(-110, 320, TimeSpan.FromMilliseconds(1100)) { RepeatBehavior = RepeatBehavior.Forever, EasingFunction = new SineEase { EasingMode = EasingMode.EaseInOut } });
            pageHost.Child = sp;
            return status;
        }

        FrameworkElement BigIcon(string glyph, Brush color)
        {
            return new Border { Width = 72, Height = 72, CornerRadius = new CornerRadius(36), Background = color, HorizontalAlignment = HorizontalAlignment.Center, Child = Glyph(glyph, 30, Brushes.White), Margin = new Thickness(0, 0, 0, 18) };
        }

        void ShowDone()
        {
            var page = new DockPanel();
            var sp = new StackPanel { VerticalAlignment = VerticalAlignment.Center, Margin = new Thickness(6, 0, 6, 10) };
            sp.Children.Add(BigIcon("", Ok));
            sp.Children.Add(new TextBlock { Text = L.S("done_t"), FontSize = 20, FontWeight = FontWeights.SemiBold, Foreground = Fg1, HorizontalAlignment = HorizontalAlignment.Center });
            sp.Children.Add(new TextBlock { Text = L.S("done_s"), FontSize = 12.5, Foreground = Fg2, TextAlignment = TextAlignment.Center, TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 10, 0, 26) });
            Check run;
            var runRow = CheckRow(L.S("run_now"), null, true, out run);
            runRow.HorizontalAlignment = HorizontalAlignment.Center;
            sp.Children.Add(runRow);
            page.Children.Add(Footer(null, Button(L.S("finish"), true, () => { if (run.Value) { try { Process.Start(Info.Exe); } catch { } } Close(); }, null)));
            page.Children.Add(sp);
            pageHost.Child = page;
        }

        void ShowError(string title, string msg)
        {
            var page = new DockPanel();
            var sp = new StackPanel { VerticalAlignment = VerticalAlignment.Center, Margin = new Thickness(6, 0, 6, 10) };
            sp.Children.Add(BigIcon("", Danger));
            sp.Children.Add(new TextBlock { Text = title, FontSize = 19, FontWeight = FontWeights.SemiBold, Foreground = Fg1, HorizontalAlignment = HorizontalAlignment.Center });
            sp.Children.Add(new TextBox { Text = msg, IsReadOnly = true, Background = Brushes.Transparent, BorderThickness = new Thickness(0), FontSize = 12.5, Foreground = Fg2, TextAlignment = TextAlignment.Center, TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 10, 0, 0) });
            page.Children.Add(Footer(null, Button(L.S("close"), false, Close, null)));
            page.Children.Add(sp);
            pageHost.Child = page;
        }

        void ShowUninstall()
        {
            headTitle.Text = L.S("w_uninstall");
            headSub.Text = L.F("un_sub", Info.Version);
            var page = new DockPanel();
            var body = new StackPanel { Margin = new Thickness(0, 6, 0, 0) };
            body.Children.Add(new TextBlock { Text = L.S("un_text"), FontSize = 13, Foreground = Fg2, TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 0, 0, 18) });
            Check data;
            body.Children.Add(CheckRow(L.S("un_data"), L.F("un_data_sub", Info.DataDir), false, out data));
            page.Children.Add(Footer(null, Button(L.S("cancel"), false, Close, null), Button(L.S("uninstall"), true, async () =>
            {
                TextBlock status = ShowProgress(L.S("uninstalling"));
                busy = true;
                bool del = data.Value;
                try
                {
                    await Task.Run(() => Engine.Uninstall(del, s => Dispatcher.BeginInvoke(new Action(() => status.Text = s))));
                    busy = false;
                    var p = new DockPanel();
                    var sp = new StackPanel { VerticalAlignment = VerticalAlignment.Center };
                    sp.Children.Add(BigIcon("", Ok));
                    sp.Children.Add(new TextBlock { Text = L.S("un_done"), FontSize = 20, FontWeight = FontWeights.SemiBold, Foreground = Fg1, HorizontalAlignment = HorizontalAlignment.Center });
                    p.Children.Add(Footer(null, Button(L.S("close"), true, Close, null)));
                    p.Children.Add(sp);
                    pageHost.Child = p;
                }
                catch (Exception ex) { busy = false; ShowError(L.S("err_un"), ex.Message); }
            }, Danger)));
            page.Children.Add(body);
            pageHost.Child = page;
        }
    }

    public static class Program
    {
        [STAThread]
        public static int Main(string[] args)
        {
            bool uninstall = args.Any(a => a.Equals("/uninstall", StringComparison.OrdinalIgnoreCase));
            using (var z = Engine.Res("app.zip")) if (z == null) uninstall = true; // the small uninstaller has no payload
            bool silent = args.Any(a => a.Equals("/S", StringComparison.OrdinalIgnoreCase) || a.Equals("/silent", StringComparison.OrdinalIgnoreCase));
            if (silent)
            {
                try
                {
                    if (uninstall) { Engine.Uninstall(false, s => { }); Engine.FinishUninstall(); }
                    else Engine.Install(new Options(), s => { });
                    return 0;
                }
                catch { return 1; }
            }
            var app = new Application();
            app.Run(new SetupWindow(uninstall));
            if (uninstall && !Engine.IsInstalled) Engine.FinishUninstall();
            return 0;
        }
    }
}
