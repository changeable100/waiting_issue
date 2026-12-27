"""参数注册表版本追踪与优化方案接入适配器（不修改 locker_model 核心）。"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import threading

from locker_model.adapters import JsonParameterProvider
from locker_model.model import validate_config


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:12]


def compute_model_version(root: Path) -> str:
    """基于 locker_model 核心代码计算版本摘要，模型更新时自动使旧缓存失效。"""
    hasher = hashlib.sha256()
    for rel in ('locker_model/model.py', 'locker_model/service.py', 'locker_model/adapters.py'):
        p = root / rel
        if p.exists():
            hasher.update(rel.encode('utf-8'))
            hasher.update(p.read_bytes())
    return f'locker-model-{hasher.hexdigest()[:10]}'


class VersionedParameterStore:
    """包装 JsonParameterProvider，自动检测文件变更并生成参数版本哈希。"""

    def __init__(self, registry_path: Path):
        self.registry_path = Path(registry_path).resolve()
        self._lock = threading.Lock()
        self._registry_sig = None
        self._registry_hash = ''
        self._provider = None
        self._scenario_cache = {}
        self._reload_registry_if_needed()

    def _file_sig(self, path: Path):
        st = path.stat()
        return (st.st_mtime_ns, st.st_size)

    def _reload_registry_if_needed(self):
        sig = self._file_sig(self.registry_path)
        if sig != self._registry_sig or self._provider is None:
            raw = self.registry_path.read_bytes()
            self._provider = JsonParameterProvider(self.registry_path)
            self._registry_sig = sig
            self._registry_hash = _sha256_bytes(raw)
            self._scenario_cache.clear()

    @property
    def registry_version(self) -> str:
        with self._lock:
            self._reload_registry_if_needed()
            return f'reg-{self._registry_hash}'

    def list_scenario_ids(self):
        with self._lock:
            self._reload_registry_if_needed()
            return list(self._provider.registry.keys())

    def get_scenario(self, scenario_id: str):
        """返回 (config深拷贝, param_version字符串)。未知场景抛 LookupError，不静默降级。"""
        with self._lock:
            self._reload_registry_if_needed()
            if scenario_id not in self._provider.registry:
                raise LookupError(f'所选场景尚无可用参数：{scenario_id}')
            target = (self.registry_path.parent / self._provider.registry[scenario_id]).resolve()
            if not target.is_relative_to(self.registry_path.parent):
                raise ValueError('配置路径不得超出注册表目录')
            sig = self._file_sig(target)
            cached = self._scenario_cache.get(scenario_id)
            if cached and cached[0] == sig:
                return deepcopy(cached[1]), cached[2]
            raw = target.read_bytes()
            config = json.loads(raw.decode('utf-8'))
            validate_config(config)
            version = f'param-{_sha256_bytes(raw)}'
            self._scenario_cache[scenario_id] = (sig, config, version)
            return deepcopy(config), version


class OptimizationResultStore:
    """读取优化模块（陈子吉）交付的候选方案 JSON；未交付前返回明确标记的接口联调占位样例。"""

    def __init__(self, primary_path: Path, placeholder_path: Path):
        self.primary_path = Path(primary_path).resolve()
        self.placeholder_path = Path(placeholder_path).resolve()

    def load(self) -> dict:
        if self.primary_path.exists():
            raw = self.primary_path.read_bytes()
            data = json.loads(raw.decode('utf-8'))
            data['loaded_from'] = str(self.primary_path.name)
            data['file_version'] = f'opt-{_sha256_bytes(raw)}'
            data['is_placeholder'] = bool(data.get('is_placeholder', False))
            return data

        raw = self.placeholder_path.read_bytes()
        data = json.loads(raw.decode('utf-8'))
        data['loaded_from'] = self.placeholder_path.name
        data['file_version'] = f'placeholder-{_sha256_bytes(raw)}'
        data['is_placeholder'] = True
        return data
