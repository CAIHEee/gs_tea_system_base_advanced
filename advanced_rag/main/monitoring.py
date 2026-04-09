"""
监控告警模块

实现企业级监控告警功能：
- 系统指标监控（CPU、内存、磁盘）
- 业务指标监控（请求量、响应时间、错误率）
- 告警规则配置
- 多渠道告警通知（邮件、Webhook）
"""

import os
import time
import psutil
import threading
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import json
from collections import deque
import requests


class AlertLevel(Enum):
    """告警级别"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class MetricType(Enum):
    """指标类型"""
    COUNTER = "counter"      # 计数器
    GAUGE = "gauge"          # 仪表盘
    HISTOGRAM = "histogram"  # 直方图


@dataclass
class AlertRule:
    """告警规则"""
    name: str
    metric_name: str
    operator: str  # >, <, >=, <=, ==, !=
    threshold: float
    duration_seconds: int = 60  # 持续时间
    level: AlertLevel = AlertLevel.WARNING
    message: str = ""
    enabled: bool = True
    
    def check(self, value: float) -> bool:
        """检查是否触发告警"""
        ops = {
            '>': lambda v, t: v > t,
            '<': lambda v, t: v < t,
            '>=': lambda v, t: v >= t,
            '<=': lambda v, t: v <= t,
            '==': lambda v, t: v == t,
            '!=': lambda v, t: v != t,
        }
        return ops.get(self.operator, lambda v, t: False)(value, self.threshold)


@dataclass
class Alert:
    """告警事件"""
    rule_name: str
    level: AlertLevel
    message: str
    metric_name: str
    metric_value: float
    threshold: float
    timestamp: datetime = field(default_factory=datetime.now)
    resolved: bool = False
    resolved_at: Optional[datetime] = None


class MetricsCollector:
    """指标收集器"""
    
    def __init__(self, max_history: int = 1000):
        self._metrics: Dict[str, Dict[str, Any]] = {}
        self._history: Dict[str, deque] = {}
        self._max_history = max_history
        self._lock = threading.Lock()
    
    def record(self, name: str, value: float, metric_type: MetricType = MetricType.GAUGE,
               tags: Dict[str, str] = None):
        """记录指标"""
        with self._lock:
            key = self._make_key(name, tags)
            
            if key not in self._metrics:
                self._metrics[key] = {
                    "name": name,
                    "type": metric_type.value,
                    "tags": tags or {},
                    "value": 0,
                    "count": 0,
                    "sum": 0,
                    "min": float('inf'),
                    "max": float('-inf'),
                }
                self._history[key] = deque(maxlen=self._max_history)
            
            metric = self._metrics[key]
            
            if metric_type == MetricType.COUNTER:
                metric["value"] += value
            else:  # GAUGE
                metric["value"] = value
            
            metric["count"] += 1
            metric["sum"] += value
            metric["min"] = min(metric["min"], value)
            metric["max"] = max(metric["max"], value)
            metric["last_updated"] = datetime.now().isoformat()
            
            self._history[key].append({
                "timestamp": datetime.now().isoformat(),
                "value": value,
            })
    
    def increment(self, name: str, tags: Dict[str, str] = None):
        """计数器增加"""
        self.record(name, 1, MetricType.COUNTER, tags)
    
    def timing(self, name: str, duration_ms: float, tags: Dict[str, str] = None):
        """记录时间指标"""
        self.record(name, duration_ms, MetricType.HISTOGRAM, tags)
    
    def get_metric(self, name: str, tags: Dict[str, str] = None) -> Optional[Dict[str, Any]]:
        """获取指标"""
        key = self._make_key(name, tags)
        return self._metrics.get(key)
    
    def get_all_metrics(self) -> Dict[str, Dict[str, Any]]:
        """获取所有指标"""
        with self._lock:
            return dict(self._metrics)
    
    def get_history(self, name: str, tags: Dict[str, str] = None, 
                    since: datetime = None) -> List[Dict[str, Any]]:
        """获取历史数据"""
        key = self._make_key(name, tags)
        history = list(self._history.get(key, []))
        
        if since:
            history = [h for h in history if datetime.fromisoformat(h["timestamp"]) >= since]
        
        return history
    
    def _make_key(self, name: str, tags: Dict[str, str] = None) -> str:
        """生成指标键"""
        if not tags:
            return name
        tag_str = ",".join(f"{k}={v}" for k, v in sorted(tags.items()))
        return f"{name}:{tag_str}"


class SystemMonitor:
    """系统监控器"""
    
    def __init__(self, collector: MetricsCollector):
        self.collector = collector
        self._running = False
        self._thread = None
        self._stop_event = threading.Event()
    
    def start(self, interval_seconds: int = 10):
        """启动监控"""
        if self._running:
            return
        
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._monitor_loop, args=(interval_seconds,), daemon=True)
        self._thread.start()
    
    def stop(self):
        """停止监控"""
        self._running = False
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=1)
    
    def _monitor_loop(self, interval: int):
        """监控循环"""
        while self._running:
            try:
                self._collect_system_metrics()
            except Exception as e:
                print(f"系统监控错误: {e}")
            
            if self._stop_event.wait(interval):
                break
    
    def _collect_system_metrics(self):
        """收集系统指标"""
        self.collector.record("system.cpu_percent", psutil.cpu_percent(interval=1))
        self.collector.record("system.memory_percent", psutil.virtual_memory().percent)
        self.collector.record("system.memory_used_gb", psutil.virtual_memory().used / (1024**3))
        self.collector.record("system.disk_percent", psutil.disk_usage('/').percent)
        
        net_io = psutil.net_io_counters()
        self.collector.record("system.network_bytes_sent", net_io.bytes_sent)
        self.collector.record("system.network_bytes_recv", net_io.bytes_recv)
        
        self.collector.record("system.process_count", len(psutil.pids()))


class AlertManager:
    """告警管理器"""
    
    def __init__(self, collector: MetricsCollector):
        self.collector = collector
        self.rules: Dict[str, AlertRule] = {}
        self.alerts: List[Alert] = []
        self._alert_state: Dict[str, List[float]] = {}
        self._lock = threading.Lock()
        self._notifiers: List[Callable] = []
    
    def add_rule(self, rule: AlertRule):
        """添加告警规则"""
        self.rules[rule.name] = rule
    
    def remove_rule(self, rule_name: str):
        """移除告警规则"""
        self.rules.pop(rule_name, None)
    
    def add_notifier(self, notifier: Callable):
        """添加通知器"""
        self._notifiers.append(notifier)
    
    def check_alerts(self):
        """检查告警"""
        with self._lock:
            for rule_name, rule in self.rules.items():
                if not rule.enabled:
                    continue
                
                metric = self.collector.get_metric(rule.metric_name)
                if not metric:
                    continue
                
                value = metric["value"]
                triggered = rule.check(value)
                
                if rule_name not in self._alert_state:
                    self._alert_state[rule_name] = []
                
                self._alert_state[rule_name].append(time.time())
                
                recent_times = [t for t in self._alert_state[rule_name] 
                               if t > time.time() - rule.duration_seconds]
                self._alert_state[rule_name] = recent_times
                
                if triggered and len(recent_times) >= 3:
                    alert = Alert(
                        rule_name=rule.name,
                        level=rule.level,
                        message=rule.message or f"{rule.metric_name} {rule.operator} {rule.threshold}",
                        metric_name=rule.metric_name,
                        metric_value=value,
                        threshold=rule.threshold,
                    )
                    self.alerts.append(alert)
                    self._notify(alert)
    
    def _notify(self, alert: Alert):
        """发送告警通知"""
        for notifier in self._notifiers:
            try:
                notifier(alert)
            except Exception as e:
                print(f"告警通知发送失败: {e}")
    
    def get_active_alerts(self) -> List[Alert]:
        """获取活跃告警"""
        return [a for a in self.alerts if not a.resolved]
    
    def resolve_alert(self, alert_index: int):
        """解决告警"""
        if 0 <= alert_index < len(self.alerts):
            self.alerts[alert_index].resolved = True
            self.alerts[alert_index].resolved_at = datetime.now()


class WebhookNotifier:
    """Webhook通知器"""
    
    def __init__(self, webhook_url: str, headers: Dict[str, str] = None):
        self.webhook_url = webhook_url
        self.headers = headers or {"Content-Type": "application/json"}
    
    def __call__(self, alert: Alert):
        """发送Webhook通知"""
        payload = {
            "alert_name": alert.rule_name,
            "level": alert.level.value,
            "message": alert.message,
            "metric_name": alert.metric_name,
            "metric_value": alert.metric_value,
            "threshold": alert.threshold,
            "timestamp": alert.timestamp.isoformat(),
        }
        
        try:
            requests.post(self.webhook_url, json=payload, headers=self.headers, timeout=5)
        except Exception as e:
            print(f"Webhook通知失败: {e}")


class EmailNotifier:
    """邮件通知器（占位实现）"""
    
    def __init__(self, smtp_server: str, smtp_port: int, 
                 sender: str, recipients: List[str]):
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.sender = sender
        self.recipients = recipients
    
    def __call__(self, alert: Alert):
        """发送邮件通知"""
        print(f"[邮件通知] {alert.level.value}: {alert.message}")
        pass


class MonitoringService:
    """监控服务"""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if hasattr(self, '_initialized') and self._initialized:
            return
        
        self.collector = MetricsCollector()
        self.system_monitor = SystemMonitor(self.collector)
        self.alert_manager = AlertManager(self.collector)
        self._alert_thread: Optional[threading.Thread] = None
        self._alert_stop_event = threading.Event()
        
        self._setup_default_rules()
        self._initialized = True
    
    def _setup_default_rules(self):
        """设置默认告警规则"""
        default_rules = [
            AlertRule(
                name="high_cpu",
                metric_name="system.cpu_percent",
                operator=">",
                threshold=80,
                duration_seconds=60,
                level=AlertLevel.WARNING,
                message="CPU使用率过高"
            ),
            AlertRule(
                name="critical_cpu",
                metric_name="system.cpu_percent",
                operator=">",
                threshold=95,
                duration_seconds=30,
                level=AlertLevel.CRITICAL,
                message="CPU使用率严重过高"
            ),
            AlertRule(
                name="high_memory",
                metric_name="system.memory_percent",
                operator=">",
                threshold=85,
                duration_seconds=60,
                level=AlertLevel.WARNING,
                message="内存使用率过高"
            ),
            AlertRule(
                name="high_error_rate",
                metric_name="api.error_rate",
                operator=">",
                threshold=5,
                duration_seconds=60,
                level=AlertLevel.ERROR,
                message="API错误率过高"
            ),
            AlertRule(
                name="slow_response",
                metric_name="api.response_time_p95",
                operator=">",
                threshold=5000,
                duration_seconds=120,
                level=AlertLevel.WARNING,
                message="API响应时间过长"
            ),
        ]
        
        for rule in default_rules:
            self.alert_manager.add_rule(rule)
    
    def start(self, system_monitor_interval: int = 10, alert_check_interval: int = 30):
        """启动监控服务"""
        self.system_monitor.start(system_monitor_interval)
        if self._alert_thread and self._alert_thread.is_alive():
            return

        self._alert_stop_event.clear()

        def alert_check_loop():
            while not self._alert_stop_event.is_set():
                self.alert_manager.check_alerts()
                if self._alert_stop_event.wait(alert_check_interval):
                    break

        self._alert_thread = threading.Thread(
            target=alert_check_loop,
            daemon=True,
            name="monitoring-alert-check",
        )
        self._alert_thread.start()

    def stop(self):
        """停止监控服务"""
        self._alert_stop_event.set()
        if self._alert_thread and self._alert_thread.is_alive():
            self._alert_thread.join(timeout=1)
        self.system_monitor.stop()
    
    def record_request(self, endpoint: str, method: str, status_code: int, 
                       duration_ms: float):
        """记录请求指标"""
        self.collector.increment("api.requests_total", {"endpoint": endpoint, "method": method})
        self.collector.timing("api.response_time", duration_ms, {"endpoint": endpoint})
        
        if status_code >= 400:
            self.collector.increment("api.errors_total", {"endpoint": endpoint, "status": str(status_code)})
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """获取指标摘要"""
        metrics = self.collector.get_all_metrics()
        active_alerts = self.alert_manager.get_active_alerts()
        
        return {
            "metrics_count": len(metrics),
            "metrics": metrics,
            "active_alerts_count": len(active_alerts),
            "active_alerts": [
                {
                    "rule": a.rule_name,
                    "level": a.level.value,
                    "message": a.message,
                    "value": a.metric_value,
                    "threshold": a.threshold,
                    "timestamp": a.timestamp.isoformat(),
                }
                for a in active_alerts
            ],
        }


monitoring_service = MonitoringService()
