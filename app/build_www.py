#!/usr/bin/env python3
"""Builds www/ for the iOS and Android apps from the published PWA (repo root).

Same app, plus what only a native app can do on a phone:
  - meeting alerts are handed to the OS, so they arrive even when the app is closed
  - backups go out through the share sheet (Files, AirDrop, Drive, mail ...)
"""
import pathlib, shutil, sys

# `python3 build_www.py ios` / `python3 build_www.py android` build the phone apps, which are listed
# on the App Store and Google Play as "Agenda to Action" (the name WEEKLINE is taken on the App Store,
# and Android follows so both stores match). The web PWA at the repo root stays WEEKLINE.
IOS = bool({'ios', 'android'} & set(sys.argv[1:]))   # True = rename to Agenda to Action
IOS_NAME = 'Agenda to Action'      # name shown inside the app
IOS_HOME = 'AgendaAction'          # home-screen / launcher name, used in Settings paths
# kept as-is: backup files say app:'WEEKLINE' so they stay readable on every platform
KEEP = ["app:'WEEKLINE'", "j.app!=='WEEKLINE'"]


def rename(s):
    if not IOS:
        return s
    s = s.replace('Settings › WEEKLINE', 'Settings › ' + IOS_HOME).replace('설정 › WEEKLINE', '설정 › ' + IOS_HOME)
    s = s.replace('Apps › WEEKLINE', 'Apps › ' + IOS_HOME).replace('애플리케이션 › WEEKLINE', '애플리케이션 › ' + IOS_HOME)
    s = s.replace("<b>WEEKLINE PRO '", "<b>PRO '")
    for i, k in enumerate(KEEP):
        s = s.replace(k, f'@@KEEP{i}@@')
    s = s.replace('WEEKLINE', IOS_NAME)
    for i, k in enumerate(KEEP):
        s = s.replace(f'@@KEEP{i}@@', k)
    return s

HERE = pathlib.Path(__file__).parent
DIST = HERE.parent  # the published PWA at the repo root
WWW = HERE / 'www'

NATIVE = r'''
/* ---------- phone app: alerts scheduled by the OS, backup through the share sheet ---------- */
/* runs inside the app scope so it can swap the browser versions of notifRow, wlNotify and wlBackup */
(function(){
  var C=window.Capacitor;if(!C||!C.isNativePlatform||!C.isNativePlatform())return;
  var LN=C.Plugins.LocalNotifications,FS=C.Plugins.Filesystem,SH=C.Plugins.Share;
  var EN=document.documentElement.lang==='en',AND=!!C.getPlatform&&C.getPlatform()==='android',perm='prompt',exact='granted',last=[];
  var TX=EN?{on:'Device alerts on · meeting prep and departure alerts arrive even when the app is closed.',
             off:AND?'Alerts are off. Turn them on in Settings › Apps › WEEKLINE › Notifications.':'Alerts are off. Turn them on in Settings › WEEKLINE › Notifications.',
             exact:'Alerts may arrive a few minutes late.',exactBtn:'Allow on-time alerts',
             btn:'Turn on meeting alerts',yes:'Meeting alerts are on',no:'Alerts were not allowed',
             saved:'Backup ready to save',fail:'Could not create the backup file'}
           :{on:'기기 알림 켜짐 · 앱을 닫아도 미팅 준비·출발 알림이 옵니다.',
             off:AND?'알림이 꺼져 있습니다. 설정 › 애플리케이션 › WEEKLINE › 알림에서 켜 주세요.':'알림이 꺼져 있습니다. 설정 › WEEKLINE › 알림에서 켜 주세요.',
             exact:'알림이 몇 분 늦게 올 수 있습니다.',exactBtn:'정시 알림 허용',
             btn:'미팅 알림 켜기',yes:'미팅 알림을 켰습니다',no:'알림이 허용되지 않았습니다',
             saved:'백업 파일을 저장할 곳을 고르세요',fail:'백업 파일을 만들지 못했습니다'};
  function hash(s){var h=7;for(var i=0;i<s.length;i++)h=(h*31+s.charCodeAt(i))|0;return (h&0x7fffffff)||1;}
  /* iOS keeps at most 64 pending alerts: hand over the next 60 (both platforms), rebuilt on every change */
  function sync(){
    if(perm!=='granted')return;
    var now=Date.now(),list=[];
    last.forEach(function(d){var p=d.id.split('-');if(p.length!==3)return;var v=d.data()||{};
      (v.items||[]).forEach(function(a){
        var t=new Date(+p[0],+p[1]-1,+p[2],0,a.at,0).getTime();if(a.sent||!a.text||t<=now+5000)return;
        list.push({id:hash(d.id+'/'+(a.id||a.at+':'+a.text)),title:'WEEKLINE',body:a.text,schedule:{at:new Date(t),allowWhileIdle:true}});});});
    list.sort(function(x,y){return x.schedule.at-y.schedule.at;});list=list.slice(0,60);
    LN.getPending().then(function(r){var ids=(r.notifications||[]).map(function(n){return {id:n.id};});return ids.length?LN.cancel({notifications:ids}):null;})
      .then(function(){return list.length?LN.schedule({notifications:list}):null;}).catch(function(){});
  }
  /* Android 12+: alarms are exact only with the "Alarms & reminders" permission, otherwise they may drift a few minutes */
  function checkExact(){if(!AND||!LN.checkExactNotificationSetting)return Promise.resolve();
    return LN.checkExactNotificationSetting().then(function(r){var v=r&&r.exact_alarm||'granted';if(v!==exact){exact=v;render();}}).catch(function(){});}
  wlNotify=function(){};   /* the OS delivers the alerts itself */
  notifRow=function(){
    if(perm==='granted'&&exact!=='granted')return '<span class="xs muted">'+TX.on+' '+TX.exact+'</span> <button class="btn" data-act="wlnotif-exact">'+TX.exactBtn+'</button>';
    if(perm==='granted')return '<span class="xs muted">'+TX.on+'</span>';
    if(perm==='denied')return '<span class="xs muted">'+TX.off+'</span>';
    return '<button class="btn" data-act="wlnotif-ios">'+TX.btn+'</button>';
  };
  wlBackup=function(){
    var data={};wlKeys().forEach(function(k){try{data[k.slice(WL.P.length)]=JSON.parse(localStorage.getItem(k));}catch(e){}});
    var name='weekline-backup-'+todayStr()+'.json';
    FS.writeFile({path:name,directory:'CACHE',encoding:'utf8',data:JSON.stringify({app:'WEEKLINE',version:1,exported:new Date().toISOString(),data:data})})
      .then(function(r){toast(TX.saved);return SH.share({title:name,files:[r.uri]});})
      .then(function(){proLS('wl_last_backup',String(Date.now()));render();})
      .catch(function(e){if(!/cancel/i.test(String(e&&e.message||e)))toast(TX.fail);});
  };
  document.addEventListener('click',function(e){
    if(e.target.closest&&e.target.closest('[data-act="wlnotif-exact"]')){LN.changeExactNotificationSetting().then(checkExact).then(sync).catch(function(){});return;}
    var b=e.target.closest&&e.target.closest('[data-act="wlnotif-ios"]');if(!b)return;
    LN.requestPermissions().then(function(r){perm=r.display;toast(perm==='granted'?TX.yes:TX.no);return checkExact();}).then(function(){render();sync();});
  });
  LN.checkPermissions().then(function(r){perm=r.display;return checkExact();}).then(function(){render();sync();}).catch(function(){});
  /* PRO purchase through Google Play / App Store (no server: the store's own purchase list is the source of truth) */
  var NP=C.Plugins.NativePurchases;
  if(NP){
    var IDS=AND?{monthly:['weekline_pro','monthly','subs'],yearly:['weekline_pro','yearly','subs'],lifetime:['weekline_pro_lifetime','','inapp']}
               :{monthly:['weekline_pro_monthly','','subs'],yearly:['weekline_pro_yearly','','subs'],lifetime:['weekline_pro_lifetime','','inapp']};
    var PX=EN?{thanks:'Thank you! PRO is on.',fail:'The purchase did not go through.',restored:'PRO restored.',none:'No PRO purchase found for this account.'}
             :{thanks:'감사합니다! PRO가 켜졌습니다.',fail:'결제가 완료되지 않았습니다.',restored:'PRO를 복원했습니다.',none:'이 계정에서 PRO 구매 내역을 찾지 못했습니다.'};
    var check=function(){return NP.getPurchases(AND?{}:{onlyCurrentEntitlements:true}).then(function(r){
      var own=(r.purchases||[]).some(function(t){return /^weekline_pro/.test(t.productIdentifier||'')&&(AND?t.purchaseState==='1':t.isActive!==false);});
      if(own!==isPro()){proLS('wl_pro',own?'1':null);render();}return own;}).catch(function(){return isPro();});};
    /* only prices from the store are shown (local currency); buttons stay disabled until they arrive */
    var prices=function(){
      var subs=AND?['weekline_pro']:['weekline_pro_monthly','weekline_pro_yearly'],got=false;
      return NP.getProducts({productIdentifiers:subs,productType:'subs'}).then(function(r){(r.products||[]).forEach(function(p){
          var k=AND?p.identifier:String(p.identifier).replace('weekline_pro_','');if(!IDS[k]||p.offerId||!p.priceString)return;PRO.prices[k]=p.priceString;got=true;if(p.offerToken)PRO.offer[k]=p.offerToken;});})
        .catch(function(){})
        .then(function(){return NP.getProducts({productIdentifiers:['weekline_pro_lifetime'],productType:'inapp'});})
        .then(function(r){(r&&r.products||[]).forEach(function(p){if(p.priceString){PRO.prices.lifetime=p.priceString;got=true;}});},function(){})
        .then(function(){PRO.state=got?'ok':'fail';render();});};
    PRO.platform=AND?'android':'ios';
    /* App Store subscriptions must link the Terms of Use; Apple's standard EULA applies */
    if(!AND)PRO.terms='https://www.apple.com/legal/internet-services/itunes/dev/stdeula/';
    var busy=false;
    PRO.store={
      buy:function(k){var x=IDS[k];if(!x||busy)return;busy=true;var o={productIdentifier:x[0],productType:x[2]};if(x[1])o.planIdentifier=x[1];if(PRO.offer[k])o.offerToken=PRO.offer[k];
        NP.purchaseProduct(o).then(function(){proLS('wl_pro','1');toast(PX.thanks);render();return check();})
          .catch(function(e){if(!/cancel/i.test(String(e&&e.message||e)))toast(PX.fail);})
          .then(function(){busy=false;});},
      restore:function(){if(busy)return;busy=true;NP.restorePurchases().catch(function(){}).then(check).then(function(own){busy=false;toast(own?PX.restored:PX.none);});},
      /* iOS: Apple's own subscription sheet; Android: Play's subscription page */
      manage:NP.manageSubscriptions?function(){NP.manageSubscriptions().catch(function(){});}:null
    };
    check();prices();
    document.addEventListener('visibilitychange',function(){if(document.hidden)return;check();if(PRO.state==='fail'){PRO.state='';prices();}});
  }
  window.claude.use('db').then(function(db){if(db)db.collection('alerts').onSnapshot(function(s){last=s.docs;sync();});});
  document.addEventListener('visibilitychange',function(){if(!document.hidden)LN.checkPermissions().then(function(r){if(r.display!==perm){perm=r.display;render();}return checkExact();}).then(sync);});
})();
'''

CSS = '''/* phone app: keep content clear of the notch / status bar */
body{padding-top:env(safe-area-inset-top,0px)}
body::before{content:"";position:fixed;top:0;left:0;right:0;height:env(safe-area-inset-top,0px);background:var(--cover);z-index:60}
</style>'''

INIT = "\nS.ui.meeting=freshMeeting();applyZoom();render();connect();\n"


def patch(src, out, links):
    s = src.read_text(encoding='utf-8')
    def rep(old, new, count=1):
        nonlocal s
        n = s.count(old)
        if n != count:
            sys.exit(f'{src}: expected {count} x {old[:60]!r}, found {n}')
        s = s.replace(old, new)
    # the app has no service worker or web manifest
    rep('<link rel="manifest" href="manifest.webmanifest">', '')
    # the app's file server answers folder paths with the root page, so link to files
    for old, new in links:
        rep(old, new)
    rep('</style>', CSS)
    rep(INIT, NATIVE + INIT)
    s = rename(s)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s, encoding='utf-8')


if WWW.exists():
    shutil.rmtree(WWW)
WWW.mkdir()
patch(DIST / 'index.html', WWW / 'index.html',
      [('href="en/"', 'href="en/index.html"'), ("location.replace('en/'+location.hash)", "location.replace('en/index.html'+location.hash)")])
patch(DIST / 'en' / 'index.html', WWW / 'en' / 'index.html', [('href="../"', 'href="../index.html"')])
for f in ['privacy.html', 'en/privacy.html']:
    t = (DIST / f).read_text(encoding='utf-8')
    assert t.count('href="./"') == 1, f
    (WWW / f).write_text(rename(t.replace('href="./"', 'href="index.html"')), encoding='utf-8')
for f in ['icon-192.png', 'apple-touch-icon.png']:
    shutil.copy(DIST / f, WWW / f)
shutil.copytree(DIST / 'fonts', WWW / 'fonts')  # handwriting and print faces, bundled so they work offline
for p in sorted(WWW.rglob('*')):
    if p.is_file():
        print(p.relative_to(WWW), p.stat().st_size)
