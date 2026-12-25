def config(explicit, env, default):
    return explicit if explicit is not None else (env if env is not None else default)
