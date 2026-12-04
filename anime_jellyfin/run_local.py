"""Central control for the standalone Jellyfin organizer (Python 3.10+)."""
import argparse
import json
import os
from pathlib import Path
import sys
import threading
import time
import traceback
import uuid
import organize_anime as organizer

BASE = Path(__file__).resolve().parent
ACTIONS = ['plan', 'move', 'undo', 'reports', 'images', 'empty', 'duplicates', 'audit', 'settings', 'rules']
LABELS = ['Preview organization', 'Apply latest move plan', 'Undo latest move journal', 'Open reports', 'Delete images and NFO', 'Remove empty directories', 'Review/delete duplicate episode releases', 'Audit media and Jellyfin (read-only)', 'Edit local settings', 'Edit local naming rules']


def run_once(argv=None, selected_action=None, activity=None):
    def ask(message):
        if activity is not None:
            activity.clear()
        try:
            return __import__('builtins').input(message)
        finally:
            if activity is not None:
                activity.set()

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--action', choices=ACTIONS)
    parser.add_argument('--apply', action='store_true', help='Execute the selected modifying action')
    args = parser.parse_args(argv)
    os.chdir(BASE)
    settings_path = BASE / 'local_settings.json'
    if not settings_path.exists():
        if args.action or args.check or args.preview:
            raise ValueError('Create local_settings.json from local_settings.example.json first')
        source = ask('Existing Anime directory: ').strip().strip('"')
        movies = ask('Existing Movies directory: ').strip().strip('"')
        settings_path.write_text(json.dumps({'source': source, 'target': source, 'movies': movies}, indent=2), encoding='utf-8')
    settings = organizer.load_json(settings_path)
    settings.setdefault('movies', str(Path(settings['source']).parent / 'Movies'))
    roots = [settings['source'], settings['movies']]
    if args.check:
        if sys.version_info < (3, 10) or not all(Path(p).is_dir() for p in roots):
            raise ValueError('Python 3.10+ and both existing media directories are required')
        print('Ready. Python and configured directories verified. No media changed.')
        return
    logs = BASE / 'logs'
    logs.mkdir(exist_ok=True)
    def save(prefix, result):
        path = logs / f'{prefix}-{uuid.uuid4().hex}.json'
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f'Report: {path}')
        return path
    def approved(word='APPLY'):
        if args.apply:
            return True
        if args.action or args.preview:
            print('Modo de previa: nenhuma alteracao sera aplicada.', flush=True)
            return False
        confirmed = ask(f'Type {word} to proceed: ').strip() == word
        if not confirmed:
            print('Cancelado: nenhuma alteracao desta etapa foi aplicada.', flush=True)
        return confirmed
    def latest(name):
        value = (logs / name).read_text(encoding='utf-8').strip()
        if Path(value).name != value or not value:
            raise ValueError('Invalid report pointer')
        return logs / value
    print('Anime Jellyfin Organizer - FAST MOVE / no content hashes / no media backups')
    print(f'Anime: {roots[0]}\nMovies: {roots[1]}')
    if selected_action:
        action = selected_action
    elif args.action:
        action = args.action
    elif args.preview:
        action = 'plan'
    else:
        for index, label in enumerate(LABELS, 1):
            print(f'{index} - {label}')
        print('0 - Exit')
        choice = ask('Option [8]: ').strip() or '8'
        if choice == '0':
            return
        if not choice.isdigit() or not 1 <= int(choice) <= len(ACTIONS):
            raise ValueError('Unknown option')
        action = ACTIONS[int(choice) - 1]
    if action == 'plan':
        plan = logs / f'plan-{uuid.uuid4().hex}.json'
        command = ['plan', '--source', roots[0], '--target', roots[0], '--movies', roots[1], '--output', str(plan)]
        rules = BASE / 'local_rules.json'
        if rules.exists():
            command.extend(['--rules', str(rules)])
        organizer.main(command)
        (logs / 'latest-plan.txt').write_text(plan.name, encoding='utf-8')
        print('Review CSV files and inferred seasons before applying. New anime-name folders are included in the preview. Pending files: logs/PENDENCIAS_ORGANIZACAO.txt.')
    elif action == 'move':
        plan = latest('latest-plan.txt')
        data = organizer.load_json(plan)
        print(f"Plan: {plan}\nMoves: {len(data['entries'])}; review cases: {len(data['review'])}")
        print('Pause downloads and Jellyfin scans before moving files. No copy fallback.')
        if approved():
            journal = logs / f'journal-{uuid.uuid4().hex}.jsonl'
            (logs / 'latest-journal.txt').write_text(journal.name, encoding='utf-8')
            organizer.main(['apply', '--plan', str(plan), '--journal', str(journal), '--mode', 'move'])
    elif action == 'undo':
        journal = latest('latest-journal.txt')
        if approved('UNDO'):
            organizer.main(['undo', '--journal', str(journal)])
    elif action == 'reports':
        os.startfile(logs)
    elif action == 'images':
        from clean_images_nfo import cleanup
        cleanup(roots, apply=approved('DELETE'))
        print('Generate a fresh move plan after cleanup.')
    elif action == 'empty':
        from clean_empty_folders import remove_empty
        data = remove_empty(roots, apply=approved('DELETE'))
        save('empty-folders', data)
        print(f"Candidates: {len(data['candidates'])}; removed: {len(data['removed'])}; errors: {len(data['errors'])}")
        if data['errors']:
            raise ValueError('Some directories could not be removed; see report')
    elif action == 'duplicates':
        from clean_duplicate_videos import plan_cleanup, execute
        provenance = BASE / 'fansub_provenance.json'
        data = plan_cleanup(roots, organizer.load_json(provenance) if provenance.exists() else {})
        report = save('duplicate-videos', data)
        print(f"Candidates: {len(data['candidates'])}; uncertain groups: {len(data['review'])}")
        print('Highest resolution first; Erai-raws preferred at equal resolution. Unknown ties remain for review.')
        if approved('DELETE'):
            try:
                execute(data)
            finally:
                report.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
                print(f"Deleted: {len(data['deleted'])}; errors: {len(data['errors'])}")
    elif action == 'audit':
        from audit_library import audit, summary
        data = audit(settings)
        save('audit', data)
        print(summary(data))
    elif action in ('settings', 'rules'):
        path = settings_path if action == 'settings' else BASE / 'local_rules.json'
        if not path.exists():
            path.write_text('{"folders": {}, "files": {}}\n', encoding='utf-8')
        os.startfile(path)


def run_visible(argv, action=None):
    """Keep output live, including while a directory inventory is running."""
    started = time.monotonic()
    stopped = threading.Event()
    activity = threading.Event()
    activity.set()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(line_buffering=True)

    def heartbeat():
        while not stopped.wait(5):
            if activity.is_set():
                print(f'[Em execucao: {int(time.monotonic() - started)}s; aguarde o resultado.]', flush=True)

    worker = threading.Thread(target=heartbeat, daemon=True)
    print('\nIniciando operacao. As mensagens e os erros aparecem nesta janela.', flush=True)
    worker.start()
    try:
        return run_once(argv, selected_action=action, activity=activity)
    finally:
        stopped.set()
        worker.join()
        print(f'Operacao encerrada apos {time.monotonic() - started:.1f}s.', flush=True)


def menu(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments:
        return run_visible(arguments)
    while True:
        print('\n=== Organizador de Animes ===', flush=True)
        for index, label in enumerate(LABELS, 1):
            print(f'{index} - {label}')
        print('0 - Sair')
        try:
            choice = input('Opcao [8]: ').strip() or '8'
        except (EOFError, KeyboardInterrupt):
            print('\nSaindo do menu.')
            return
        if choice == '0':
            return
        if not choice.isdigit() or not 1 <= int(choice) <= len(ACTIONS):
            print('Opcao invalida. Escolha um numero de 0 a 10.', flush=True)
            continue
        action = ACTIONS[int(choice) - 1]
        print(f'\nSelecionado: {LABELS[int(choice) - 1]}', flush=True)
        try:
            run_visible([], action)
        except KeyboardInterrupt:
            print('\nOperacao interrompida. Confira o relatorio/journal antes de repetir.', flush=True)
        except EOFError:
            print('\nEntrada encerrada. Nenhuma confirmacao foi concedida.', flush=True)
            return
        except Exception:
            print('\nERRO: a operacao nao terminou normalmente. Detalhes:', file=sys.stderr, flush=True)
            traceback.print_exc()
        try:
            input('\nPressione ENTER para voltar ao menu (o resultado acima permanece visivel)...')
        except (EOFError, KeyboardInterrupt):
            print('\nSaindo do menu.')
            return


if __name__ == '__main__':
    try:
        menu()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
