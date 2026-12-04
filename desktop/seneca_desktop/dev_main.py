"""Source-only native QA entry point. Excluded from frozen release builds."""
from .__main__ import main as run_app


def add_checks(parser):
    checks=parser.add_mutually_exclusive_group()
    checks.add_argument('--school-smoke',metavar='REPORT',help='Local second-brain and school-day fixtures; no real providers')
    checks.add_argument('--support-smoke',metavar='REPORT',help='Combined student-update fixtures; disposable profile and no real providers')
    checks.add_argument('--workspace-smoke',metavar='REPORT',help='Explicit local workspace/document/quick-chat fixtures; no provider calls')
    checks.add_argument('--update-smoke',metavar='REPORT',help='Explicit real public release download QA; never installs')
    checks.add_argument('--profile-smoke',metavar='REPORT',help='Disposable Windows encrypted-profile persistence QA')
    checks.add_argument('--package-smoke',metavar='REPORT',help='Packaged assets, fonts, typeset math and disconnected provider check')
    checks.add_argument('--smoke-test',metavar='REPORT',help='Native renderer fixture')
    checks.add_argument('--student-smoke',metavar='REPORT',help='Native student UI with a labeled HTTP fixture')
    checks.add_argument('--voice-smoke',metavar='REPORT',help='Synthetic voice fixture; never opens real audio devices')
    checks.add_argument('--tools-smoke',metavar='REPORT',help='Disposable files and a synthetic Calculator launcher')
    checks.add_argument('--health-smoke',metavar='REPORT',help='Sanitized diagnostics and simulated renderer-recovery check')
    checks.add_argument('--soak-smoke',metavar='REPORT',help='Timed avatar-only endurance/performance check; no providers or tools')
    parser.add_argument('--soak-seconds',type=int,default=60,help='Endurance duration, 10–3600 seconds')


def controller_for(window, args):
    controller=None
    if args.school_smoke:
        from .school_smoke import SchoolSmoke
        controller=SchoolSmoke(window,args.school_smoke)
    elif args.support_smoke:
        from .support_smoke import SupportSmoke
        controller=SupportSmoke(window,args.support_smoke)
    elif args.workspace_smoke:
        from .workspace_smoke import WorkspaceSmoke
        controller=WorkspaceSmoke(window,args.workspace_smoke)
    elif args.update_smoke:
        from .update_smoke import UpdateSmoke
        controller=UpdateSmoke(window,args.update_smoke)
    elif args.profile_smoke:
        from .profile_smoke import ProfileSmoke
        controller=ProfileSmoke(window,args.profile_smoke)
    elif args.package_smoke:
        from .package_smoke import PackageSmoke
        controller=PackageSmoke(window,args.package_smoke)
    elif args.smoke_test:
        from .smoke import NativeSmoke
        controller=NativeSmoke(window,args.smoke_test)
    elif args.student_smoke:
        from .student_smoke import StudentSmoke
        controller=StudentSmoke(window,args.student_smoke)
    elif args.voice_smoke:
        from .voice_smoke import VoiceSmoke
        controller=VoiceSmoke(window,args.voice_smoke)
    elif args.tools_smoke:
        from .tools_smoke import ToolsSmoke
        controller=ToolsSmoke(window,args.tools_smoke)
    elif args.health_smoke:
        from .health_smoke import HealthSmoke
        controller=HealthSmoke(window,args.health_smoke)
    elif args.soak_smoke:
        from .soak import Soak
        controller=Soak(window,args.soak_smoke,args.soak_seconds)
    return controller


if __name__ == '__main__':
    raise SystemExit(run_app(add_checks=add_checks, controller_for=controller_for))
