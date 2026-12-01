class Registry:
    def __init__(self):
        self._handlers = {}

    def command(self, key):
        def decorate(handler):
            self._handlers[key] = handler
            return handler

        return decorate

    def dispatch(self, key):
        return self._handlers[key]()


public = Registry()
private = Registry()
