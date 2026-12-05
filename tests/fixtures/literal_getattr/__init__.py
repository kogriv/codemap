class Active:
    def _dispatch(self, value=17, *, extra=0):
        return value + extra


class Spare:
    def _dispatch(self):
        return 42


class Runner:
    def local(self):
        receiver = Active()
        return getattr(receiver, "_dispatch")(extra=2)


def identity(value):
    return value


def inline():
    return getattr(Active(), "_dispatch")(identity(20), extra=3)


def splat(*args, **kwargs):
    return getattr(Active(), "_dispatch")(*args, **kwargs)


def repeated():
    receiver = Active()
    getattr(receiver, "_dispatch")(1)
    assert hasattr(receiver, "_dispatch")
    result = getattr(receiver, "_dispatch")(extra=2)
    return result, [receiver]
