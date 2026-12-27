"""线程安全、带参数版本与模型版本键的 LRU 缓存。"""
from collections import OrderedDict
import copy
import threading


class VersionedLRUCache:
    """缓存键必须包含模型版本与参数版本，防止参数更新后命中过期结果。"""

    def __init__(self, maxsize=128):
        if maxsize < 1:
            raise ValueError('maxsize 必须为正整数')
        self.maxsize = maxsize
        self._data = OrderedDict()
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0
        self._evictions = 0

    def get(self, key):
        with self._lock:
            if key not in self._data:
                self._misses += 1
                return None
            self._data.move_to_end(key)
            self._hits += 1
            return copy.deepcopy(self._data[key])

    def set(self, key, value):
        with self._lock:
            if key in self._data:
                self._data.move_to_end(key)
            self._data[key] = copy.deepcopy(value)
            while len(self._data) > self.maxsize:
                self._data.popitem(last=False)
                self._evictions += 1

    def clear(self):
        with self._lock:
            self._data.clear()

    def stats(self):
        with self._lock:
            total = self._hits + self._misses
            return {
                'entries': len(self._data),
                'maxsize': self.maxsize,
                'hits': self._hits,
                'misses': self._misses,
                'evictions': self._evictions,
                'hit_rate': round(self._hits / total, 4) if total else 0.0,
            }
