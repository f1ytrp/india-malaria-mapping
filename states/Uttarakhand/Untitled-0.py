import importlib, sys
for mod in list(sys.modules.keys()):
    if 'state_config' in mod:
        del sys.modules[mod]