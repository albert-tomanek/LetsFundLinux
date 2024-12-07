import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, Gdk, Gio

def list_model_find(lm, find_func):
    for i in range(lm.get_n_items()):
        item = lm.get_item(i)
        if find_func(item):
            return (item, i)
    return (None, None)

class LMIter:
    def __init__(self, lm):
        self.lm = lm
        self.i = 0

    def __iter__(self):
        return self

    def __next__(self):
        if self.i < self.lm.get_n_items():
            item = self.lm.get_item(self.i)
            self.i += 1
            return item
        else:
            raise StopIteration

def new_signal_list_item_factory(setup=None, teardown=None, bind=None, unbind=None) -> Gtk.SignalListItemFactory:
    f = Gtk.SignalListItemFactory();

    if setup:
        f.connect("setup", lambda t, li: setup(f, li))
    if teardown:
        f.connect("teardown", lambda t, li: teardown(f, li))
    if bind:
        f.connect("bind", lambda t, li: bind(f, li))
    if unbind:
        f.connect("unbind", lambda t, li: unbind(f, li))

    return f