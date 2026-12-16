"""Launch the existing local server with inherited Gemini variables. No Gemini call."""
import argparse
import os
from pathlib import Path
import sys

from smartnutrifit.chatbot import GeminiClient

ROOT = Path(__file__).resolve().parent


def is_project_server(process, root, port):
    """Never print a process command or its environment; never stop another app."""
    try:
        command = process.cmdline()
        return (process.name().lower() in ('python.exe', 'pythonw.exe', 'python') and
                Path(process.cwd()).resolve() == root.resolve() and
                any(Path(part).name == 'analyse_nutrition.py' for part in command[1:]) and
                '--port' in command and command[command.index('--port') + 1] == str(port))
    except Exception:
        return False


def prepare_port(root, port, restart, processes=None):
    # psutil is already installed with the existing runtime; no installation here.
    if processes is None:
        import psutil as processes
    try:
        listeners = [c for c in processes.net_connections(kind='tcp')
                     if c.status == 'LISTEN' and c.laddr.port == port]
    except Exception:
        raise RuntimeError('Impossible de vérifier le port local ; aucun processus arrêté.') from None
    if not listeners:
        return
    pids = {c.pid for c in listeners}
    if None in pids or len(pids) != 1:
        raise RuntimeError('Le port a plusieurs propriétaires ou reste inaccessible ; aucun processus arrêté.')
    try:
        process = processes.Process(next(iter(pids)))
    except Exception:
        raise RuntimeError('Impossible d’identifier le serveur ; aucun processus arrêté.') from None
    if not is_project_server(process, root, port):
        raise RuntimeError('Le port est occupé par une autre application ; aucun processus arrêté.')
    if not restart:
        raise RuntimeError('Une instance Smart NutriFit utilise déjà ce port. Relancez avec --restart pour la remplacer.')
    # A Windows venv may have a launcher parent and a worker. They are one server.
    try:
        parent = process.parent()
        parent_owned = parent is not None and is_project_server(parent, root, port)
        process.terminate()
        process.wait(timeout=5)
        if parent_owned:
            try:
                if parent.is_running():
                    parent.terminate()
                    parent.wait(timeout=5)
            except processes.NoSuchProcess:
                pass
    except Exception:
        raise RuntimeError('Arrêt du serveur incomplet. Vérifiez le port avant de relancer ; aucune autre application arrêtée.') from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--restart', action='store_true', help='Replace only this project server on the selected port')
    parser.add_argument('--port', type=int, default=8768)
    parser.add_argument('--device', default='cuda:0')
    parser.add_argument('--model', type=Path)
    parser.add_argument('--demo-chicken-only', action='store_true')
    parser.add_argument('--demo-salmon-only', action='store_true')
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error('Port invalide.')
    selected_model = None
    if args.model is not None:
        selected_model = (args.model if args.model.is_absolute() else ROOT / args.model).resolve()
        if not selected_model.is_file():
            print('Checkpoint sélectionné absent. Aucun serveur arrêté.', file=sys.stderr)
            return 2
    # Check before touching the running application. These are presence/format checks,
    # not a claim that the key has been authenticated by Google.
    if not GeminiClient.configured():
        print('Variables Gemini absentes ou invalides dans CE processus. Définissez GEMINI_API_KEY et GEMINI_MODEL dans le même PowerShell. Serveur existant conservé.', file=sys.stderr)
        return 2
    python = ROOT / '.venv/Scripts/python.exe'
    if not python.is_file():
        print('Environnement .venv introuvable. Aucun serveur arrêté.', file=sys.stderr)
        return 2
    try:
        prepare_port(ROOT, args.port, args.restart)
    except (RuntimeError, ImportError) as error:
        # Only fixed local errors, never raw provider or environment data.
        print(str(error) if isinstance(error, RuntimeError) else 'Inspection du port indisponible : psutil manquant.', file=sys.stderr)
        return 2
    command = [str(python), '-B', str(ROOT / 'analyse_nutrition.py'), '--port', str(args.port),
               '--photo-workflow', '--device', args.device]
    if selected_model is not None:
        command.extend(['--model', str(selected_model)])
    if args.demo_chicken_only:
        command.append('--demo-chicken-only')
    if args.demo_salmon_only:
        command.append('--demo-salmon-only')
    print('Variables Gemini présentes. Démarrage du serveur avec le même environnement ; aucune clé affichée ni appel Gemini effectué.', flush=True)
    os.chdir(ROOT)
    os.execv(str(python), command)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
