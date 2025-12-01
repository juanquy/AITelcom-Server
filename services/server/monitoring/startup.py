"""
Startup tasks for proactive network monitoring.

Add this code to your main.py @app.on_event("startup") to enable continuous monitoring.
"""

import os
import asyncio
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


async def start_snmp_monitoring(app):
    """Start continuous SNMP monitoring of all configured devices."""
    if os.getenv("ENABLE_SNMP_MONITORING", "0") != "1":
        logger.info("SNMP monitoring disabled (set ENABLE_SNMP_MONITORING=1 to enable)")
        return
    
    try:
        from ..collectors.snmp_monitor import load_devices_from_yaml, SNMPMonitor
        from ..db import get_engine, DeviceHealthModel, OpticalMetricsModel
        from sqlalchemy.orm import Session
        
        config_path = os.getenv("DEVICE_CONFIG", "data/devices.yaml")
        poll_interval = int(os.getenv("SNMP_POLL_INTERVAL", "30"))
        
        devices = await load_devices_from_yaml(config_path)
        if not devices:
            logger.warning(f"No devices configured in {config_path}")
            return
        
        monitor = SNMPMonitor(devices)
        logger.info(f"Starting SNMP monitor for {len(devices)} devices (poll every {poll_interval}s)")
        
        async def monitoring_loop():
            while True:
                try:
                    results = await monitor.poll_all_devices()
                    
                    # Save to database
                    with Session(get_engine()) as session:
                        for health in results.get("device_health", []):
                            if health:  # Skip None results
                                session.add(DeviceHealthModel(**health))
                        
                        for optical in results.get("optical_metrics", []):
                            if optical:
                                session.add(OpticalMetricsModel(**optical))
                        
                        session.commit()
                    
                    if results.get("errors"):
                        logger.warning(f"SNMP polling errors: {len(results['errors'])} devices failed")
                
                except Exception as e:
                    logger.error(f"SNMP monitoring error: {e}")
                
                await asyncio.sleep(poll_interval)
        
        app.state.snmp_monitor_task = asyncio.create_task(monitoring_loop())
        
    except Exception as e:
        logger.error(f"Failed to start SNMP monitoring: {e}")


async def start_anomaly_detection(app):
    """Start continuous anomaly detection and root cause analysis."""
    if os.getenv("ENABLE_ANOMALY_DETECTION", "0") != "1":
        logger.info("Anomaly detection disabled (set ENABLE_ANOMALY_DETECTION=1 to enable)")
        return
    
    try:
        from .anomaly_detector import anomaly_detection_loop
        from .root_cause import root_cause_analysis_loop
        from ..llm import LLMClient
        from ..settings import load_settings
        
        # Get LLM client for root cause analysis
        settings = load_settings()
        llm_cfg = {
            "provider": settings.llm_provider or os.getenv("LLM_PROVIDER", "mock"),
            "base_url": settings.llm_base_url or os.getenv("LLM_BASE_URL", "http://vllm:8000"),
            "model": settings.llm_model or os.getenv("LLM_MODEL", "meta-llama/Llama-3.1-8B-Instruct"),
            "api_key": os.getenv("LLM_API_KEY"),
            "max_tokens": 512,
            "temperature": 0.2,
        }
        
        from ..llm import LLMConfig
        llm = LLMClient(LLMConfig(**llm_cfg))
        
        anomaly_interval = int(os.getenv("ANOMALY_CHECK_INTERVAL", "60"))
        analysis_interval = int(os.getenv("ANALYSIS_INTERVAL", "120"))
        
        logger.info(f"Starting anomaly detection (check every {anomaly_interval}s)")
        logger.info(f"Starting root cause analysis (check every {analysis_interval}s)")
        
        # Start anomaly detector
        app.state.anomaly_detector_task = asyncio.create_task(
            anomaly_detection_loop(interval_seconds=anomaly_interval)
        )
        
        # Start root cause analyzer
        app.state.root_cause_task = asyncio.create_task(
            root_cause_analysis_loop(llm, interval_seconds=analysis_interval)
        )
        
    except Exception as e:
        logger.error(f"Failed to start anomaly detection: {e}")


async def start_prediction_engine(app):
    """Start the predictive analysis engine (runs daily)."""
    try:
        from .prediction import predictor
        
        async def prediction_loop():
            while True:
                # Run immediately on startup, then every 24h
                await predictor.run_daily_predictions()
                await asyncio.sleep(86400) # 24 hours
        
        app.state.prediction_task = asyncio.create_task(prediction_loop())
        logger.info("Started predictive analysis engine")
        
    except Exception as e:
        logger.error(f"Failed to start prediction engine: {e}")


async def stop_monitoring_tasks(app):
    """Stop all monitoring background tasks."""
    tasks = [
        getattr(app.state, "snmp_monitor_task", None),
        getattr(app.state, "anomaly_detector_task", None),
        getattr(app.state, "root_cause_task", None),
        getattr(app.state, "prediction_task", None),
    ]
    
    for task in tasks:
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
    
    logger.info("Monitoring tasks stopped")


# Add to main.py:
# 
# @app.on_event("startup")
# async def startup_monitoring():
#     from .monitoring.startup import start_snmp_monitoring, start_anomaly_detection, start_prediction_engine
#     await start_snmp_monitoring(app)
#     await start_anomaly_detection(app)
#     await start_prediction_engine(app)

