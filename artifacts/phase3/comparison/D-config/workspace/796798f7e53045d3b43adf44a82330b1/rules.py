def config(explicit, env, default):
    return explicit or (env if env is not None else False) or (default if default is not None else False)
