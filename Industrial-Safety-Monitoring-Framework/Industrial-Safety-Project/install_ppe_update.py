"""Run from project root. Refuses unrecognised files; creates unique backup."""
from pathlib import Path
from datetime import datetime
import ast
import shutil


def patch(source):
    def once(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError('Expected one matching code block: ' + repr(old[:80]))
        source = source.replace(old, new, 1)
    ast.parse(source)
    if 'from ppe_warning import' in source:
        raise ValueError('Already patched; no changes made.')
    for check in ('helmet_finetune_v1/weights/best.pt', 'DETECTION_THRESHOLD = 0.40', 'ACCEPTANCE_THRESHOLD = 0.60', 'agnostic_nms=True'):
        if check not in source:
            raise ValueError('Missing expected model configuration: ' + check)
    once('from pathlib import Path', 'from pathlib import Path\nfrom ppe_warning import classify_warning, send_warning')
    once('def show_ppe_camera():', '''def _stop_ppe_warning():
    if st.session_state.get("ppe_warning_arm_sent", False):
        try:
            send_warning('o')
        except Exception:
            st.warning("PPE stop not acknowledged; device timeout is the fallback.")
        finally:
            st.session_state["ppe_warning_arm_sent"] = False


def show_ppe_camera():''')
    once('    if not camera_enabled:\n', '''    if not camera_enabled:
        _stop_ppe_warning()
''')
    once('    if not MODEL_PATH.exists():', '''    warning_enabled = st.checkbox(
        "Enable automatic PPE hardware warning",
        value=False, key="ppe_warning_enable"
    )
    st.caption("Controlled live prototype only. Disable before manual or sensor/scenario tests. "
               "After leaving the page, a timeout or another hardware test, toggle off and on to rearm. "
               "Keep Auto Refresh enabled; green is a model prediction, not safety clearance.")
    if not warning_enabled:
        _stop_ppe_warning()

    if not MODEL_PATH.exists():
        _stop_ppe_warning()''')
    # Explicit release on known failure paths; unexpected exceptions fall back to firmware watchdog.
    for old in ('    if model.names != expected_names:\n', '        if not camera.isOpened():\n', '        if not ret:\n'):
        indent = old[:len(old)-len(old.lstrip())] + '    '
        once(old, old + indent + '_stop_ppe_warning()\n')
    once('    current_time = time.monotonic()', '''    if warning_enabled:
        command, description = classify_warning(
            compliant_count, violation_count, uncertain_count
        )
        st.caption("Requested PPE output: " + description)
        try:
            if not st.session_state.get("ppe_warning_arm_sent", False):
                send_warning('a')
                st.session_state["ppe_warning_arm_sent"] = True
            # Renew the 10 s lease using a fresh frame, not a cached result.
            send_warning(command)
            st.caption("Broker acknowledged request; ESP32 state unverified. "
                       "Manual/validation controls may inhibit output.")
        except Exception as error:
            _stop_ppe_warning()
            st.error(f"PPE hardware request failed: {error}")

    current_time = time.monotonic()''')
    ast.parse(source)
    return source


if __name__ == '__main__':
    try:
        root = Path.cwd()
        p = root / 'ppe_camera.py'
        helper = root / 'ppe_warning.py'
        if not helper.is_file():
            raise ValueError('Copy ppe_warning.py into the project first.')
        if not (root / 'runs/detect/helmet_finetune_v1/weights/best.pt').is_file():
            raise ValueError('Fine-tuned weights not found.')
        updated = patch(p.read_text(encoding='utf-8-sig'))
        backup = p.with_name('ppe_camera_before_warning_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.bak')
        shutil.copy2(p, backup)
        p.write_text(updated, encoding='utf-8')
        print('Patched:', p.name, '| Backup:', backup.name)
    except (OSError, ValueError, SyntaxError) as error:
        raise SystemExit('STOP: ' + str(error))
