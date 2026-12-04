import multiprocessing

if __name__ == '__main__':
    multiprocessing.freeze_support()
    from seneca_desktop.__main__ import main
    raise SystemExit(main())
