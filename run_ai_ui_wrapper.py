import runpy, sys, traceback
p = r'e:\New folder\KHAMINYU III\ai_design_ui.py'
out = r'e:\New folder\ai_ui_run.log'
with open(out, 'w', encoding='utf-8') as f:
    old_out = sys.stdout
    old_err = sys.stderr
    sys.stdout = f
    sys.stderr = f
    try:
        print('RUN START')
        runpy.run_path(p, run_name='__main__')
    except Exception:
        traceback.print_exc()
    finally:
        print('RUN END')
        sys.stdout = old_out
        sys.stderr = old_err
print('Wrapper finished, log at', out)
