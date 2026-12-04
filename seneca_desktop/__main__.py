import argparse
import json
import os
import sys
import time


def main(*, add_checks=None, controller_for=None):
    launch_started=time.monotonic()
    parser=argparse.ArgumentParser(description='Seneca illustrated desktop companion')
    parser.add_argument('--software-rendering',action='store_true',help='Use local software WebGL for GPU troubleshooting')
    parser.add_argument('--safe-mode',action='store_true',help='Quiet recovery mode; a fresh launch also uses software graphics')
    info=parser.add_mutually_exclusive_group()
    info.add_argument('--diagnostics',action='store_true',help='Print sanitized package/runtime facts without starting the GUI')
    info.add_argument('--verify-package',action='store_true',help='Verify the downloaded source bundle against its unsigned manifest')
    info.add_argument('--diagnostics-file',metavar='PATH',help='Write sanitized package/runtime facts to a file')
    if add_checks:
        add_checks(parser)
    launch_url = sys.argv[1] if len(sys.argv) == 2 and sys.argv[1].startswith('seneca-study://') else ''
    args=parser.parse_args([] if launch_url else None)
    smoke=bool(add_checks and any(value for name,value in vars(args).items() if
                                  name.endswith('_smoke') or name=='smoke_test'))
    if smoke:
        if args.safe_mode or args.diagnostics or args.verify_package or args.diagnostics_file:
            parser.error('Choose recovery/diagnostics or a single native check.')
        if not 10 <= args.soak_seconds <= 3600:
            parser.error('Soak duration must be 10–3600 seconds.')
    if args.diagnostics or args.diagnostics_file:
        from .diagnostics import runtime_report
        text = json.dumps(runtime_report(), indent=2)+'\n'
        if args.diagnostics_file:
            from pathlib import Path
            with Path(args.diagnostics_file).open('x', encoding='utf-8') as output:
                output.write(text)
        else:
            print(text, end='')
        return 0
    if args.verify_package:
        from pathlib import Path
        from .release_core import verify_manifest
        result=({'status':'unavailable','checked':0,'issues':['source_manifest_check_requires_the_source_bundle']} if getattr(sys,'frozen',False) else verify_manifest(Path(__file__).resolve().parents[1]))
        print(json.dumps(result,indent=2));return 0 if result['status']=='passed' else 1
    recorder=None
    if not smoke:
        try:
            from .crash_core import CrashStore,CrashRecorder,default_root
            recorder=CrashRecorder(CrashStore(default_root()));recorder.install()
        except OSError:pass
    # Informational commands above need no GUI/audio backend, renderer or account.
    from PySide6.QtCore import QCoreApplication,QEvent,Qt
    from PySide6.QtWidgets import QApplication

    class SenecaApplication(QApplication):
        def event(self, event):
            if event.type() == QEvent.Type.FileOpen and event.url().scheme() == 'seneca-study':
                handler = getattr(self, 'deep_link_handler', None)
                if handler:
                    handler(event.url().toString())
                return True
            return super().event(event)
    from .web_runtime import register_scheme
    software=args.software_rendering or args.safe_mode
    if software:
        os.environ['QSG_RHI_BACKEND']='opengl'
        from PySide6.QtQuick import QQuickWindow,QSGRendererInterface
        QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)
        flags=os.environ.get('QTWEBENGINE_CHROMIUM_FLAGS','')
        os.environ['QTWEBENGINE_CHROMIUM_FLAGS']=flags+' --disable-gpu-compositing --use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist'
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts);register_scheme()
    from .windows_identity import set_app_id
    set_app_id()
    app=SenecaApplication(sys.argv[:1]);app.setApplicationName('Seneca');app.setOrganizationName('SenecaProject');app.setQuitOnLastWindowClosed(False)
    from .typography import apply_typography
    apply_typography(app)
    from .single_instance import SingleInstance
    instance=SingleInstance(app,recovery=args.safe_mode, deep_link=launch_url)
    if not smoke and not instance.acquire():
        if recorder:recorder.uninstall()
        return 0
    if recorder:recorder.start_session()
    from .window import CompanionWindow
    from .saved_state import SavedState
    profile=None if smoke else SavedState(app, use_sqlite=True)
    if profile:
        from .daily_extras import apply_scale
        from .ui.typography import apply_theme
        apply_theme(app,profile.data.get('theme'),rescale=False)
        apply_scale(profile.data.get('interface_scale',100))
        if not args.safe_mode:
            from .account_controller import AccountController
            profile.account = AccountController(profile)
            app.deep_link_handler = profile.account.callback
            instance.auth_link.connect(profile.account.callback)
    window=CompanionWindow(started_at=launch_started,profile=profile,crash_recorder=recorder);window.software_rendering=software
    instance.restore.connect(lambda:(window.show_companion(),window.open_controls()))
    instance.recover.connect(window.enter_safe_mode)
    window.show_companion()
    if args.safe_mode:window.enter_safe_mode()
    controller = controller_for(window, args) if smoke else None
    if controller:
        controller.start()
    result=app.exec()
    window.page.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    window.web.runtime_objects[0].deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    window.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    if recorder:recorder.clean_session();recorder.uninstall()
    return result

if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    raise SystemExit(main())
