"""Read-only fixed local security queries and reviewed regular-file SHA-256."""
import hashlib,os
from .tool_files import selected_path,parent_guard,regular,identity,check_cancel

MAX_HASH=2*1024*1024*1024
SECURITY_SCRIPT=r'''
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
$report=@{}
try {
 $m=Get-MpComputerStatus -ErrorAction Stop
 $report.Defender=@{AntivirusEnabled=$m.AntivirusEnabled;RealTimeProtectionEnabled=$m.RealTimeProtectionEnabled;ServiceEnabled=$m.AMServiceEnabled;SignatureUpdated=$m.AntivirusSignatureLastUpdated.ToString('o')}
} catch { $report.Defender=@{Status='Unavailable on this account or machine'} }
try {
 $report.Firewall=@(Get-NetFirewallProfile -ErrorAction Stop | ForEach-Object { @{Name=$_.Name;Enabled=$_.Enabled.ToString();DefaultInbound=$_.DefaultInboundAction.ToString();DefaultOutbound=$_.DefaultOutboundAction.ToString()} })
} catch { $report.Firewall=@{Status='Unavailable on this account or machine'} }
$report | ConvertTo-Json -Depth 5 -Compress
'''
CONNECTION_SCRIPT=r'''
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
$report=@{}
try { $report.Interfaces=@(Get-NetIPAddress -ErrorAction Stop | Select-Object -First 40 InterfaceAlias,IPAddress,AddressFamily,PrefixLength) } catch { $report.Interfaces=@{Status='Unavailable'} }
try { $report.EstablishedTCP=@(Get-NetTCPConnection -State Established -ErrorAction Stop | Select-Object -First 100 LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess) } catch { $report.EstablishedTCP=@{Status='Unavailable or none'} }
$report | ConvertTo-Json -Depth 5 -Compress
'''
SCRIPTS={'security':SECURITY_SCRIPT,'connections':CONNECTION_SCRIPT}


def hash_plan(value):
    path=selected_path(value,extensions=None,allow_system=True)
    with parent_guard(path) as parent:
        info=parent.stat(path.name);regular(info)
        if info.st_size>MAX_HASH:raise ValueError('Choose a regular local file up to 2 GiB.')
        return str(path),identity(info)


def hash_file(plan,cancel=None):
    value,expected=plan;path=selected_path(value,extensions=None,allow_system=True);digest=hashlib.sha256()
    with parent_guard(path) as parent:
        with os.fdopen(parent.read_fd(path.name),'rb') as source:
            info=os.fstat(source.fileno());regular(info)
            if identity(info)!=tuple(expected) or info.st_size>MAX_HASH:raise ValueError('The file changed after review.')
            while True:
                check_cancel(cancel);chunk=source.read(1024*1024)
                if not chunk:break
                digest.update(chunk)
            if identity(os.fstat(source.fileno()))!=identity(info):raise ValueError('The file changed while being hashed.')
    check_cancel(cancel);return {'file':path.name,'bytes':info.st_size,'sha256':digest.hexdigest()}
