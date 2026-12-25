import glob, re
from pathlib import Path

SRC = 'TMessagesProj/src/main/java/org/telegram/'

def patch(path, anchor, code, before=False):
    p = Path(path)
    s = p.read_text(encoding='utf-8')
    if anchor not in s:
        raise SystemExit('Не найдено место в ' + path + ': ' + anchor)
    new = code + anchor if before else anchor + code
    p.write_text(s.replace(anchor, new, 1), encoding='utf-8')

# 1. Название в текстах
word = re.compile(r'(?<![./@\w])Telegram(?!\.\w|[\w/])')
for f in glob.glob('TMessagesProj*/src/main/res/values*/strings.xml'):
    p = Path(f)
    s = p.read_text(encoding='utf-8')
    s = re.sub(r'>[^<]*<', lambda m: word.sub('AnonGram', m.group()), s)
    p.write_text(s, encoding='utf-8')

# 2. Tor включён с первого запуска
patch(SRC + 'tgnet/ConnectionsManager.java',
      'SharedPreferences preferences = MessagesController.getGlobalMainSettings();',
      '''{
            MessagesController.getGlobalMainSettings().edit()
                .putBoolean("proxy_enabled", true)
                .putString("proxy_ip", "127.0.0.1")
                .putInt("proxy_port", 9050)
                .putString("proxy_user", "")
                .putString("proxy_pass", "")
                .putString("proxy_secret", "")
                .commit();
        }
        ''', before=True)

# 3. Экран «Анонимность»
Path(SRC + 'ui/AnonymityActivity.java').write_text('''package org.telegram.ui;

import android.content.Context;
import android.content.SharedPreferences;
import android.widget.LinearLayout;

import org.telegram.messenger.MessagesController;
import org.telegram.messenger.R;
import org.telegram.tgnet.ConnectionsManager;
import org.telegram.ui.ActionBar.ActionBar;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Cells.TextCheckCell;

public class AnonymityActivity extends BaseFragment {
    @Override
    public android.view.View createView(Context context) {
        actionBar.setBackButtonImage(R.drawable.ic_ab_back);
        actionBar.setTitle("Анонимность");
        actionBar.setActionBarMenuOnItemClick(new ActionBar.ActionBarMenuOnItemClick() {
            @Override
            public void onItemClick(int id) {
                if (id == -1) finishFragment();
            }
        });
        LinearLayout root = new LinearLayout(context);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundGray));

        TextCheckCell tor = new TextCheckCell(context);
        tor.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
        tor.setTextAndCheck("Только через Tor (всегда)", true, false);
        root.addView(tor);
        fragmentView = root;
        return fragmentView;
    }
}
''', encoding='utf-8')

# 4. Кнопка в «Конфиденциальности»
patch(SRC + 'ui/PrivacySettingsActivity.java',
      'listView.setAdapter(listAdapter);',
      '''
        android.widget.Button anon = new android.widget.Button(context);
        anon.setText("Анонимность");
        anon.setOnClickListener(v -> presentFragment(new AnonymityActivity()));
        frameLayout.addView(anon, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, 48, android.view.Gravity.BOTTOM, 16, 0, 16, 16));''')

# 5. Значок приложения
import shutil

res = Path('TMessagesProj/src/main/res')
for d in ('drawable-nodpi', 'mipmap-xxxhdpi', 'mipmap-anydpi-v26'):
    (res / d).mkdir(parents=True, exist_ok=True)
shutil.copy('.github/icon.png', res / 'drawable-nodpi/anon_logo.png')
shutil.copy('.github/icon.png', res / 'mipmap-xxxhdpi/anon_icon.png')
(res / 'drawable-nodpi/anon_fg.xml').write_text(
    '<inset xmlns:android="http://schemas.android.com/apk/res/android" '
    'android:drawable="@drawable/anon_logo" android:inset="14%" />\n')
(res / 'mipmap-anydpi-v26/anon_icon.xml').write_text(
    '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
    '  <background android:drawable="@android:color/black" />\n'
    '  <foreground android:drawable="@drawable/anon_fg" />\n'
    '</adaptive-icon>\n')

total = 0
for f in glob.glob('TMessagesProj*/**/AndroidManifest*.xml', recursive=True):
    if '/build/' in f:
        continue
    p = Path(f)
    s, n = re.subn(r'android:(icon|roundIcon)="@mipmap/[^"]+"',
                   r'android:\1="@mipmap/anon_icon"', p.read_text(encoding='utf-8'))
    p.write_text(s, encoding='utf-8')
    total += n
if not total:
    raise SystemExit('Значок в манифестах не найден')

# 6. Любая настройка прокси заменяется на Tor
p = Path(SRC + 'tgnet/ConnectionsManager.java')
s = p.read_text(encoding='utf-8')
m = re.search(r'public static void setProxySettings\(boolean (\w+), String (\w+), int (\w+), '
              r'String (\w+), String (\w+), String (\w+)\)\s*\{', s)
if not m:
    raise SystemExit('Не найден setProxySettings')
on, host, port, user, pw, secret = m.groups()
force = f'\n        {on} = true; {host} = "127.0.0.1"; {port} = 9050; {user} = ""; {pw} = ""; {secret} = "";'
p.write_text(s[:m.end()] + force + s[m.end():], encoding='utf-8')

# 7. Обычные HTTP-запросы приложения тоже через Tor
patch(SRC + 'messenger/ApplicationLoader.java', 'super.onCreate();', """
        java.net.ProxySelector.setDefault(new java.net.ProxySelector() {
            @Override
            public java.util.List<java.net.Proxy> select(java.net.URI uri) {
                return java.util.Collections.singletonList(new java.net.Proxy(java.net.Proxy.Type.SOCKS,
                    java.net.InetSocketAddress.createUnresolved("127.0.0.1", 9050)));
            }
            @Override
            public void connectFailed(java.net.URI uri, java.net.SocketAddress sa, java.io.IOException e) {}
        });""")

# 8. Название устройства и язык, одинаковые у всех
p = Path(SRC + 'tgnet/ConnectionsManager.java')
s = p.read_text(encoding='utf-8')
m = re.search(r'public void init\(([^)]*)\)\s*\{', s)
names = [a.split()[-1] for a in m.group(1).split(',')] if m else []
values = {'deviceModel': 'AnonGram', 'systemVersion': 'Android',
          'langCode': 'en', 'systemLangCode': 'en'}
if 'deviceModel' not in names or 'systemVersion' not in names:
    raise SystemExit('Не найден init в ConnectionsManager')
code = ''.join(f'\n        {k} = "{v}";' for k, v in values.items() if k in names)
p.write_text(s[:m.end()] + code + s[m.end():], encoding='utf-8')
