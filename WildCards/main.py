import webview
import threading
import time
import os
import signal
import sys
import subprocess
from app import app

window = None
my_pid = os.getpid()
exit_flag = False
PORT = 7891
URL = f"http://127.0.0.1:{PORT}"

def ultra_kill():
    global exit_flag
    if exit_flag:
        return
    exit_flag = True
    
    try:
        if sys.platform == 'win32':
            subprocess.Popen(['taskkill', '/F', '/T', '/PID', str(my_pid)],
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,
                           shell=True)
    except:
        pass

    try:
        import psutil
        parent = psutil.Process(my_pid)
        for child in parent.children(recursive=True):
            try:
                child.kill()
            except:
                pass
        try:
            parent.kill()
        except:
            pass
    except:
        pass
    
    try:
        if sys.platform != 'win32':
            os.killpg(os.getpgid(my_pid), signal.SIGKILL)
    except:
        pass
    
    try:
        time.sleep(0.1)
        os._exit(0)
    except:
        pass

def handle_signals(sig, frame):
    ultra_kill()

try:
    signal.signal(signal.SIGINT, handle_signals)
    signal.signal(signal.SIGTERM, handle_signals)
    if hasattr(signal, 'SIGBREAK'):
        signal.signal(signal.SIGBREAK, handle_signals)
except:
    pass

def exception_handler(exc_type, exc_value, exc_tb):
    if exit_flag:
        return
    ultra_kill()

sys.excepthook = exception_handler

def start_server():
    try:
        import logging
        logging.getLogger('werkzeug').setLevel(logging.ERROR)
        app.run(host='127.0.0.1', port=PORT, threaded=True, debug=False, use_reloader=False)
    except:
        pass

class Api:
    def toggle_fullscreen(self):
        if window and not exit_flag:
            try:
                window.toggle_fullscreen()
            except:
                pass
    
    def go_back(self):
        if window and not exit_flag:
            try:
                window.evaluate_js('window.history.back();')
            except:
                pass
    
    def exit_app(self):
        ultra_kill()
    
    def zoom(self, factor):
        if window and not exit_flag:
            try:
                window.evaluate_js(f"document.body.style.zoom = {factor}; localStorage.setItem('appZoom', {factor});")
            except:
                pass

SMART_INJECTION = """
(function() {
    'use strict';
    if (window.__SMART_FEATURES_LOADED__) return;
    window.__SMART_FEATURES_LOADED__ = true;
    
    let currentZoom = parseFloat(localStorage.getItem('appZoom')) || 1.0;
    
    function setZoom(zoom) {
        currentZoom = zoom;
        document.body.style.zoom = currentZoom;
        localStorage.setItem('appZoom', currentZoom);
    }
    
    setZoom(currentZoom);
    
    const bodyObserver = new MutationObserver(function(mutations) {
        const currentBodyZoom = parseFloat(document.body.style.zoom) || 1.0;
        if (Math.abs(currentBodyZoom - currentZoom) > 0.01) {
            document.body.style.zoom = currentZoom;
        }
    });
    
    bodyObserver.observe(document.body, { attributes: true, attributeFilter: ['style'] });
    
    function handleKeyboard(e) {
        if (e.key === 'F11') {
            e.preventDefault(); e.stopPropagation();
            if (window.pywebview?.api?.toggle_fullscreen) window.pywebview.api.toggle_fullscreen();
            return false;
        }
        if (e.key === 'Escape' && e.ctrlKey) {
            e.preventDefault(); e.stopPropagation();
            if (window.pywebview?.api?.exit_app) window.pywebview.api.exit_app();
            return false;
        }
        if (e.ctrlKey || e.metaKey) {
            if (e.key === '+' || e.key === '=') {
                e.preventDefault(); e.stopPropagation(); setZoom(Math.min(currentZoom + 0.1, 3.0)); return false;
            }
            if (e.key === '-') {
                e.preventDefault(); e.stopPropagation(); setZoom(Math.max(currentZoom - 0.1, 0.3)); return false;
            }
            if (e.key === '0') {
                e.preventDefault(); e.stopPropagation(); setZoom(1.0); return false;
            }
        }
    }
    
    document.addEventListener('keydown', handleKeyboard, true);
    window.addEventListener('keydown', handleKeyboard, true);
    window.addEventListener('wheel', function(e) { if (e.ctrlKey) e.preventDefault(); }, { passive: false });
})();
"""

def on_loaded():
    if not exit_flag:
        time.sleep(0.1)
        if window:
            try:
                window.evaluate_js(SMART_INJECTION)
            except:
                pass

def on_closing():
    ultra_kill()
    return False

def wait_for_server():
    import socket
    for _ in range(50):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            if sock.connect_ex(('127.0.0.1', PORT)) == 0:
                sock.close()
                return True
            sock.close()
        except:
            pass
        time.sleep(0.1)
    return False

def start_gui():
    global window
    
    if not wait_for_server():
        print("Error: Flask server did not start in time.")
        os._exit(1)
    
    api = Api()
    
    try:
        window = webview.create_window(
            title='⚡ WildCard Studio',
            url=URL,
            width=1380,
            height=900,
            min_size=(960, 680),
            resizable=True,
            confirm_close=False,
            text_select=True,
            js_api=api
        )
        
        window.events.loaded += on_loaded
        window.events.closing += on_closing
        
        webview.start(debug=False)
        
    except Exception as e:
        print(f"Error starting webview: {e}")
    finally:
        ultra_kill()

if __name__ == '__main__':
    server_thread = threading.Thread(target=start_server, daemon=True)
    server_thread.start()
    
    try:
        start_gui()
    except KeyboardInterrupt:
        ultra_kill()
    except Exception:
        ultra_kill()