"""Build, install and inspect offline textbook packs. Run from desktop/.

  python tools/build_pack.py build FOLDER OUTPUT.senecapack
  python tools/build_pack.py install PACK.senecapack [--replace]
  python tools/build_pack.py search "question" [--limit 4]
  python tools/build_pack.py tier
"""
import argparse
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from seneca_desktop import hardware_tier  # noqa: E402
from seneca_desktop.pack_core import PackLibrary, build_pack, default_root  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    build = commands.add_parser('build')
    build.add_argument('folder', type=Path)
    build.add_argument('output', type=Path)
    install = commands.add_parser('install')
    install.add_argument('pack', type=Path)
    install.add_argument('--replace', action='store_true')
    install.add_argument('--root', type=Path)
    search = commands.add_parser('search')
    search.add_argument('question')
    search.add_argument('--limit', type=int, default=4)
    search.add_argument('--root', type=Path)
    commands.add_parser('tier')
    args = parser.parse_args(argv)
    try:
        if args.command == 'build':
            info, count, digest = build_pack(args.folder, args.output)
            print(f'{info["id"]}: {len(info["sources"])} sources, {count} passages\nsha256 {digest}')
        elif args.command == 'install':
            library = PackLibrary(args.root or default_root())
            print('Installed', library.install(args.pack, replace=args.replace))
        elif args.command == 'search':
            library = PackLibrary(args.root or default_root())
            for name in library.problems:
                print('Skipped damaged pack:', name, file=sys.stderr)
            for excerpt in library.search(args.question, args.limit, 600):
                print(f'[{excerpt.citation}] {excerpt.name} · {excerpt.label}\n{excerpt.text}\n')
        else:
            memory = hardware_tier.total_memory()
            cpus = os.cpu_count()
            print(hardware_tier.summary(hardware_tier.recommend(memory, cpus), memory, cpus))
    except (OSError, ValueError) as error:
        print('Error:', error, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
