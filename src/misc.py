import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, Gdk, Gio
from gi.repository import GObject, GLib

def idle_add_once(fn):
    def wrapper():
        fn()
        return False
    GLib.idle_add(wrapper)

def invoke_on_main(method, args):
    GLib.idle_add(lambda: method(*args))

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

class ListSum(GObject.Object):
    sum = GObject.Property(type=int, default=10)

    def __init__(self, lm, prop_name, _item_type=None, **kwargs):
        super(GObject.Object, self).__init__(**kwargs)
        self._item_type = _item_type  # This is a hack because Gtk.FilterListModel does not seem to pass through the item type from the list it's filtering.

        self.lm, self.prop_name = lm, prop_name
        self.watches = []   # The objects in this array keep alive callbacks listening to updates on the object in the equivalent place in this.lm
        self.on_items_changed(lm, 0, 0, lm.get_n_items())

        lm.connect("items-changed", self.on_items_changed)

    def on_items_changed(self, lm, pos, removed, added):
        for _ in range(removed):
            self.watches.pop(pos).unwatch()
        for i in range(added):
            exp = Gtk.PropertyExpression.new(self._item_type, None, self.prop_name)
            self.watches.insert(pos+i, exp.watch(self.lm.get_item(pos+i), lambda: self.compute_sum()))

        self.compute_sum()

    def compute_sum(self):
        n = 0
        for item in LMIter(self.lm):
            n += item.get_property(self.prop_name)

        self.props.sum = n
