import time
import winsound
import plyer
import threading
import tkinter as tk
from tkinter import scrolledtext, filedialog, messagebox
from datetime import datetime
import re
import csv
import json
import os
import random
import math
from collections import deque
from urllib.request import urlopen
from urllib.error import URLError
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Auto-download correct chromedriver
try:
    from webdriver_manager.chrome import ChromeDriverManager
    WEBDRIVER_MANAGER_AVAILABLE = True
except ImportError:
    WEBDRIVER_MANAGER_AVAILABLE = False

# Try to import PyTorch for neural network
try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    PYTORCH_AVAILABLE = True
    # Use CUDA if available
    DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"PyTorch using: {DEVICE}")
except ImportError:
    PYTORCH_AVAILABLE = False
    DEVICE = None
    print("PyTorch not available, using basic predictions")

# Try to import matplotlib for chart
try:
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    import matplotlib.dates as mdates
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False

# Dark mode colors
DARK_THEME = {

    'bg': '#1e1e1e',
    'fg': '#ffffff',
    'btn_bg': '#3c3c3c',
    'btn_fg': '#ffffff',
    'text_bg': '#2d2d2d',
    'text_fg': '#d4d4d4',
    'accent': '#007acc'
}

LIGHT_THEME = {
    'bg': '#f0f0f0',
    'fg': '#000000',
    'btn_bg': '#e1e1e1',
    'btn_fg': '#000000',
    'text_bg': '#ffffff',
    'text_fg': '#000000',
    'accent': '#0066cc'
}


class GoldBotUI:
    def __init__(self, root):
        self.root = root
        self.root.title("SafeGold Price Monitor")
        self.root.geometry("700x550")
        
        self.bot_thread = None
        self.stop_event = threading.Event()
        self.driver = None
        self.driver_lock = threading.Lock()
        self.is_running = False
        self.logs = []
        self.min_price = None
        self.max_price = None
        self.last_rate = None
        self.same_price_count = 0  # Count consecutive same prices
        self.last_refresh_time = None  # Track last page refresh time
        self.price_history = deque(maxlen=1000)  # Store last 1000 prices for better patterns
        self.time_history = deque(maxlen=1000)  # Store timestamps
        self.auto_restart = True  # Auto-restart on error
        self.error_count = 0  # Track consecutive errors
        self.session_start_time = None  # Track session start
        self.total_price_changes = 0  # Count price changes in session
        self.last_checked_time = None  # Last price check time
        self.dark_mode = True  # Start with dark mode
        self.current_theme = DARK_THEME
        self.all_widgets = []  # Track widgets for theme changes
        
        # PyTorch Model (primary if available)
        self.pytorch_model = None
        self.optimizer = None
        self.criterion = None
        if PYTORCH_AVAILABLE:
            self.pytorch_model = self.load_or_create_pytorch_model()
            print(f"PyTorch model loaded on {DEVICE}")
        
        # Legacy Reinforcement Learning Model (fallback)
        self.rl_model = self.load_or_create_model()
        self.pending_prediction = None  # Store (prediction, price_at_prediction, features)
        self.prediction_wait_count = 0  # Wait N readings before checking outcome
        self.rl_stats = {'correct': 0, 'wrong': 0, 'total': 0}  # Session stats
        self.all_time_stats = self.load_all_time_stats()  # Persistent stats
        
        # Experience Replay Buffer
        self.experience_buffer = deque(maxlen=500)  # Store past experiences
        self.experience_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "experience.json")
        self.load_experience_buffer()
        
        # Ensemble Models (3 neural networks with different initializations)
        self.ensemble_models = self.load_or_create_ensemble()
        
        # Confidence Calibration
        self.confidence_bins = {i: {'correct': 0, 'total': 0} for i in range(0, 100, 10)}  # 0-9, 10-19, etc.
        self.load_confidence_calibration()
        
        # Last logged rate (for only logging changes)
        self.last_logged_rate = None
        
        # Historical Data Persistence
        self.historical_data_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "price_history.csv")
        self.load_historical_data()
        
        # External Market Data (USD/INR, market status)
        self.usd_inr_rate = None
        self.market_status = 'unknown'  # 'open', 'closed', 'unknown'
        self.last_external_fetch = None
        self.external_fetch_interval = 300  # Fetch every 5 minutes
        
        # Custom Price Alerts
        # Each alert: {'price': float, 'condition': 'below'|'above'|'equals', 'message': str, 'enabled': bool, 'triggered': bool}
        self.custom_alerts = []
        self.alerts_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "custom_alerts.json")
        self.load_custom_alerts()
        
        # Longer prediction timeframe (wait 15 readings = ~45 seconds)
        self.prediction_verification_wait = 15
        
        self.create_widgets()
        self.apply_theme()  # Apply initial theme
    
    def beep_async(self, frequency, duration):
        """Play beep in separate thread to avoid blocking"""
        def _beep():
            try:
                winsound.Beep(frequency, duration)
            except Exception:
                pass
        threading.Thread(target=_beep, daemon=True).start()
    
    def play_alert_sound(self, duration_seconds=5):
        """Play loud alert sound for specified duration (default 5 seconds)"""
        def _play_alert():
            try:
                end_time = time.time() + duration_seconds
                frequencies = [1000, 1500, 1200, 1800, 1000]  # Varying frequencies for attention
                i = 0
                while time.time() < end_time:
                    freq = frequencies[i % len(frequencies)]
                    winsound.Beep(freq, 400)  # 400ms beeps
                    time.sleep(0.1)  # Small gap between beeps
                    i += 1
            except Exception:
                pass
        threading.Thread(target=_play_alert, daemon=True).start()
    
    def show_windows_notification(self, title, message):
        """Show Windows notification using multiple methods for reliability"""
        def _notify():
            try:
                # Method 1: Try plyer first
                plyer.notification.notify(
                    title=title,
                    message=message,
                    timeout=10,
                    app_name="GoldBot"
                ) #type:ignore
            except Exception:
                pass
            
            try:
                # Method 2: Windows toast notification via PowerShell (backup)
                import subprocess
                ps_script = f'''
                [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
                [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
                $template = @"
                <toast>
                    <visual>
                        <binding template="ToastText02">
                            <text id="1">{title}</text>
                            <text id="2">{message}</text>
                        </binding>
                    </visual>
                    <audio src="ms-winsoundevent:Notification.Looping.Alarm" loop="true"/>
                </toast>
"@
                $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
                $xml.LoadXml($template)
                $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
                [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("GoldBot").Show($toast)
                '''
                subprocess.Popen(['powershell', '-WindowStyle', 'Hidden', '-Command', ps_script], 
                               creationflags=subprocess.CREATE_NO_WINDOW)
            except Exception:
                pass
        
        threading.Thread(target=_notify, daemon=True).start()
    
    # ==================== HISTORICAL DATA PERSISTENCE ====================
    
    def load_historical_data(self):
        """Load historical price data from CSV file on startup"""
        if not os.path.exists(self.historical_data_path):
            return
        
        try:
            with open(self.historical_data_path, 'r', newline='') as f:
                reader = csv.DictReader(f)
                count = 0
                for row in reader:
                    try:
                        price = float(row['price'])
                        timestamp = datetime.strptime(row['timestamp'], '%Y-%m-%d %H:%M:%S')
                        self.price_history.append(price)
                        self.time_history.append(timestamp)
                        count += 1
                    except (ValueError, KeyError):
                        continue
                if count > 0:
                    print(f"Loaded {count} historical price records")
        except Exception as e:
            print(f"Error loading historical data: {e}")
    
    def save_price_to_history(self, price, timestamp=None):
        """Append a new price reading to the CSV file"""
        if timestamp is None:
            timestamp = datetime.now()
        
        file_exists = os.path.exists(self.historical_data_path)
        
        try:
            with open(self.historical_data_path, 'a', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=['timestamp', 'price', 'usd_inr', 'hour', 'minute', 'day_of_week'])
                if not file_exists:
                    writer.writeheader()
                writer.writerow({
                    'timestamp': timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                    'price': price,
                    'usd_inr': self.usd_inr_rate or '',
                    'hour': timestamp.hour,
                    'minute': timestamp.minute,
                    'day_of_week': timestamp.weekday()  # 0=Monday, 6=Sunday
                })
        except Exception as e:
            print(f"Error saving price: {e}")
    
    def get_historical_stats(self):
        """Get statistics from historical data"""
        if not os.path.exists(self.historical_data_path):
            return None
        
        prices = []
        try:
            with open(self.historical_data_path, 'r', newline='') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    try:
                        prices.append(float(row['price']))
                    except:
                        continue
        except:
            return None
        
        if len(prices) < 10:
            return None
        
        return {
            'total_records': len(prices),
            'min_price': min(prices),
            'max_price': max(prices),
            'avg_price': sum(prices) / len(prices),
            'last_100_avg': sum(prices[-100:]) / min(100, len(prices)) if prices else 0
        }
    
    # ==================== EXTERNAL MARKET DATA ====================
    
    def fetch_usd_inr_rate(self):
        """Fetch current USD/INR exchange rate from free API"""
        try:
            # Using exchangerate-api.com free tier (no API key needed for basic)
            url = "https://api.exchangerate-api.com/v4/latest/USD"
            with urlopen(url, timeout=10) as response:
                data = json.loads(response.read().decode())
                self.usd_inr_rate = data['rates'].get('INR', None)
                return self.usd_inr_rate
        except (URLError, json.JSONDecodeError, KeyError) as e:
            # Fallback: try alternative API
            try:
                url = "https://open.er-api.com/v6/latest/USD"
                with urlopen(url, timeout=10) as response:
                    data = json.loads(response.read().decode())
                    self.usd_inr_rate = data['rates'].get('INR', None)
                    return self.usd_inr_rate
            except:
                return None
        except:
            return None
    
    def get_market_status(self):
        """Determine if major gold markets are open based on time"""
        now = datetime.now()
        hour = now.hour
        day = now.weekday()  # 0=Monday, 6=Sunday
        
        # Weekend - markets mostly closed
        if day >= 5:  # Saturday or Sunday
            self.market_status = 'weekend'
            return 'weekend'
        
        # India market hours (MCX): 9:00 AM - 11:30 PM IST
        # Since we're in IST, check local time
        if 9 <= hour < 23 or (hour == 23 and now.minute <= 30):
            self.market_status = 'india_open'
        elif 0 <= hour < 9:
            self.market_status = 'india_closed'
        else:
            self.market_status = 'india_closed'
        
        # US market influence (COMEX): ~6:30 PM - 1:30 AM IST
        if 18 <= hour <= 23 or 0 <= hour < 2:
            self.market_status = 'us_active'
        
        return self.market_status
    
    def fetch_external_data(self):
        """Fetch external market data (runs in background)"""
        def _fetch():
            now = datetime.now()
            
            # Check if we need to fetch (every 5 minutes)
            if self.last_external_fetch:
                elapsed = (now - self.last_external_fetch).total_seconds()
                if elapsed < self.external_fetch_interval:
                    return
            
            # Fetch USD/INR rate
            rate = self.fetch_usd_inr_rate()
            if rate:
                self.root.after(0, lambda r=rate: self.log(f"📊 USD/INR: {r:.2f}"))
            
            # Get market status
            status = self.get_market_status()
            
            self.last_external_fetch = now
        
        threading.Thread(target=_fetch, daemon=True).start()

    def fetch_gold_rate_from_api(self):
        """Fetch gold buy rate from SafeGold backend API as fallback."""
        api_url = "https://website-backend.safegold.com/api/v1/metal/prices/buy/gold_9999?has_discount=0&discount_type=upi"
        try:
            with urlopen(api_url, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))
                rate = data.get("rate")
                if rate is None:
                    return None
                return float(rate)
        except (URLError, json.JSONDecodeError, ValueError, TypeError, KeyError):
            return None
        except Exception:
            return None

    def fetch_gold_rate_selenium_or_api(self, wait):
        """Try Selenium with updated XPath; fallback to API if UI changes again."""
        updated_xpath = '//*[@id="buy-grow-section"]/div[1]/div[2]/div/div[1]/div[1]/p[2]'

        # Try Selenium first using the updated site structure.
        try:
            element = wait.until(EC.visibility_of_element_located((By.XPATH, updated_xpath)))
            text = element.text
            price_match = re.search(r'[\d,]+\.?\d*', text.replace(',', ''))
            if price_match:
                return float(price_match.group()), "selenium"
        except Exception:
            pass

        # If Selenium locator fails, use backend API so monitoring can continue.
        api_rate = self.fetch_gold_rate_from_api()
        if api_rate is not None:
            return api_rate, "api"

        return None, "none"
    
    # ==================== END EXTERNAL DATA ====================
    
    # ==================== CUSTOM PRICE ALERTS ====================
    
    def load_custom_alerts(self):
        """Load custom alerts from file"""
        if os.path.exists(self.alerts_path):
            try:
                with open(self.alerts_path, 'r') as f:
                    self.custom_alerts = json.load(f)
                    # Reset triggered status on load
                    for alert in self.custom_alerts:
                        alert['triggered'] = False
            except:
                self.custom_alerts = []
    
    def save_custom_alerts(self):
        """Save custom alerts to file"""
        try:
            with open(self.alerts_path, 'w') as f:
                json.dump(self.custom_alerts, f, indent=2)
        except Exception as e:
            print(f"Error saving alerts: {e}")
    
    def add_custom_alert(self, price, condition, message, enabled=True, interval_seconds=30, sound_duration=5):
        """Add a new custom alert"""
        alert = {
            'price': float(price),
            'condition': condition,  # 'below', 'above', 'equals'
            'message': message,
            'enabled': enabled,
            'triggered': False,
            'interval_seconds': interval_seconds,  # How often to repeat alert (default 30s)
            'sound_duration': sound_duration,  # How long the sound plays (default 5s)
            'last_triggered_time': None
        }
        self.custom_alerts.append(alert)
        self.save_custom_alerts()
        return alert
    
    def remove_custom_alert(self, index):
        """Remove an alert by index"""
        if 0 <= index < len(self.custom_alerts):
            del self.custom_alerts[index]
            self.save_custom_alerts()
    
    def check_custom_alerts(self, current_price):
        """Check all custom alerts against current price - alerts repeat based on user-defined interval"""
        current_time = datetime.now()
        
        for i, alert in enumerate(self.custom_alerts):
            if not alert['enabled']:
                continue
            
            condition_met = False
            condition = alert['condition']
            target_price = alert['price']
            
            if condition == 'below' and current_price <= target_price:
                condition_met = True
            elif condition == 'above' and current_price >= target_price:
                condition_met = True
            elif condition == 'equals' and abs(current_price - target_price) < 1:  # Within ₹1
                condition_met = True
            
            if condition_met:
                # Get user-configured interval (default 30 seconds for old alerts)
                interval_seconds = alert.get('interval_seconds', 30)
                
                # Check if we should alert (first time or interval passed since last alert)
                last_triggered = alert.get('last_triggered_time')
                should_alert_now = False
                
                if last_triggered is None:
                    should_alert_now = True
                else:
                    # Parse last triggered time
                    try:
                        last_time = datetime.strptime(last_triggered, '%Y-%m-%d %H:%M:%S')
                        time_since_last = (current_time - last_time).total_seconds()
                        if time_since_last >= interval_seconds:
                            should_alert_now = True
                    except (ValueError, TypeError):
                        should_alert_now = True
                
                if should_alert_now:
                    alert['triggered'] = True
                    alert['last_triggered_time'] = current_time.strftime('%Y-%m-%d %H:%M:%S')
                    self.trigger_custom_alert(alert, current_price)
                    self.save_custom_alerts()
            else:
                # Price moved out of range - mark as not triggered but keep last_triggered_time
                # This prevents rapid re-triggering on price oscillation
                if alert.get('triggered', False):
                    alert['triggered'] = False
                    # Don't reset last_triggered_time to prevent rapid alerts on bounce
                    self.save_custom_alerts()
    
    def trigger_custom_alert(self, alert, current_price):
        """Trigger a custom alert with loud sound and notification"""
        condition_text = {
            'below': '≤',
            'above': '≥', 
            'equals': '='
        }.get(alert['condition'], '')
        
        # Log the alert
        self.root.after(0, lambda: self.log(f"🔔 ALERT: {alert['message']}"))
        self.root.after(0, lambda p=current_price, t=alert['price']: 
                       self.log(f"   Price ₹{p} {condition_text} Target ₹{t}"))
        
        # Get sound duration from alert settings (default 5 seconds)
        sound_duration = alert.get('sound_duration', 5)
        
        # Play loud alert sound for the configured duration
        self.play_alert_sound(duration_seconds=sound_duration)
        
        # Show notification using reliable method
        notification_msg = f"{alert['message']}\nCurrent: ₹{current_price} | Target: ₹{alert['price']}"
        self.show_windows_notification("🔔 Gold Price Alert!", notification_msg)
        
        # Also flash the window to get attention
        try:
            self.root.after(0, lambda: self.root.focus_force())
            self.root.after(0, lambda: self.root.lift())
            self.root.after(0, lambda: self.root.attributes('-topmost', True))
            self.root.after(1000, lambda: self.root.attributes('-topmost', False))
        except Exception:
            pass
    
    def reset_alert_triggers(self):
        """Reset all triggered alerts so they can fire again immediately"""
        for alert in self.custom_alerts:
            alert['triggered'] = False
            alert['last_triggered_time'] = None  # Clear timing so it fires immediately
        self.save_custom_alerts()
    
    def open_alerts_manager(self):
        """Open the alerts manager dialog"""
        AlertsManagerDialog(self.root, self)
    
    # ==================== END CUSTOM ALERTS ====================

    
    def create_widgets(self):
        # Button frame
        btn_frame = tk.Frame(self.root)
        btn_frame.pack(pady=10)
        
        self.start_btn = tk.Button(btn_frame, text="Start Bot", command=self.start_bot, width=15)
        self.start_btn.pack(side=tk.LEFT, padx=5)
        
        self.stop_btn = tk.Button(btn_frame, text="Stop Bot", command=self.stop_bot, width=15, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        
        self.download_btn = tk.Button(btn_frame, text="Download Logs", command=self.download_logs, width=15)
        self.download_btn.pack(side=tk.LEFT, padx=5)
        
        if MATPLOTLIB_AVAILABLE:
            self.chart_btn = tk.Button(btn_frame, text="Show Chart", command=self.show_chart, width=12)
            self.chart_btn.pack(side=tk.LEFT, padx=5)
        
        # Second row of buttons
        btn_frame2 = tk.Frame(self.root)
        btn_frame2.pack(pady=5)
        
        self.csv_btn = tk.Button(btn_frame2, text="Export CSV", command=self.export_csv, width=12)
        self.csv_btn.pack(side=tk.LEFT, padx=5)
        
        self.theme_btn = tk.Button(btn_frame2, text="☼ Light Mode", command=self.toggle_theme, width=12)
        self.theme_btn.pack(side=tk.LEFT, padx=5)
        
        self.alerts_btn = tk.Button(btn_frame2, text="🔔 Alerts", command=self.open_alerts_manager, width=10)
        self.alerts_btn.pack(side=tk.LEFT, padx=5)
        
        # Status and last checked frame
        status_frame = tk.Frame(self.root)
        status_frame.pack(pady=5)
        
        self.status_label = tk.Label(status_frame, text="Status: Stopped", fg="red", font=("Consolas", 10))
        self.status_label.pack(side=tk.LEFT, padx=10)
        
        self.last_checked_label = tk.Label(status_frame, text="Last checked: --", font=("Consolas", 9))
        self.last_checked_label.pack(side=tk.LEFT, padx=10)
        
        self.trend_label = tk.Label(status_frame, text="Trend: --", font=("Consolas", 9, "bold"))
        self.trend_label.pack(side=tk.LEFT, padx=10)
        
        # Current Price display (prominent)
        current_price_frame = tk.Frame(self.root)
        current_price_frame.pack(pady=5)
        
        tk.Label(current_price_frame, text="Current Price:", font=("Consolas", 12)).pack(side=tk.LEFT, padx=5)
        self.current_price_label = tk.Label(current_price_frame, text="--", font=("Consolas", 16, "bold"), fg="blue")
        self.current_price_label.pack(side=tk.LEFT, padx=5)
        
        self.price_change_label = tk.Label(current_price_frame, text="", font=("Consolas", 12))
        self.price_change_label.pack(side=tk.LEFT, padx=10)
        
        # Price tracking frame (min/max)
        price_frame = tk.Frame(self.root)
        price_frame.pack(pady=5)
        
        tk.Label(price_frame, text="Min Price:", font=("Consolas", 10)).pack(side=tk.LEFT, padx=5)
        self.min_price_label = tk.Label(price_frame, text="--", font=("Consolas", 10, "bold"), fg="green")
        self.min_price_label.pack(side=tk.LEFT, padx=5)
        
        tk.Label(price_frame, text="Max Price:", font=("Consolas", 10)).pack(side=tk.LEFT, padx=20)
        self.max_price_label = tk.Label(price_frame, text="--", font=("Consolas", 10, "bold"), fg="red")
        self.max_price_label.pack(side=tk.LEFT, padx=5)
        
        # Analysis frame (Signal, Confidence, Volatility)
        analysis_frame = tk.Frame(self.root)
        analysis_frame.pack(pady=5)
        
        tk.Label(analysis_frame, text="Signal:", font=("Consolas", 10)).pack(side=tk.LEFT, padx=5)
        self.signal_label = tk.Label(analysis_frame, text="WAIT", font=("Consolas", 11, "bold"), fg="gray")
        self.signal_label.pack(side=tk.LEFT, padx=5)
        
        tk.Label(analysis_frame, text="Confidence:", font=("Consolas", 10)).pack(side=tk.LEFT, padx=15)
        self.confidence_label = tk.Label(analysis_frame, text="--", font=("Consolas", 10, "bold"))
        self.confidence_label.pack(side=tk.LEFT, padx=5)
        
        tk.Label(analysis_frame, text="Volatility:", font=("Consolas", 10)).pack(side=tk.LEFT, padx=15)
        self.volatility_label = tk.Label(analysis_frame, text="--", font=("Consolas", 10))
        self.volatility_label.pack(side=tk.LEFT, padx=5)
        
        # RL Prediction frame
        rl_frame = tk.Frame(self.root)
        rl_frame.pack(pady=5)
        
        tk.Label(rl_frame, text="🤖 AI Prediction:", font=("Consolas", 10, "bold")).pack(side=tk.LEFT, padx=5)
        self.rl_prediction_label = tk.Label(rl_frame, text="Learning...", font=("Consolas", 11, "bold"), fg="gray")
        self.rl_prediction_label.pack(side=tk.LEFT, padx=5)
        
        tk.Label(rl_frame, text="Session Acc:", font=("Consolas", 9)).pack(side=tk.LEFT, padx=10)
        self.session_accuracy_label = tk.Label(rl_frame, text="--", font=("Consolas", 10, "bold"))
        self.session_accuracy_label.pack(side=tk.LEFT, padx=3)
        
        tk.Label(rl_frame, text="All-Time Acc:", font=("Consolas", 9)).pack(side=tk.LEFT, padx=10)
        self.alltime_accuracy_label = tk.Label(rl_frame, text="--", font=("Consolas", 10, "bold"))
        self.alltime_accuracy_label.pack(side=tk.LEFT, padx=3)
        
        # Log text area
        log_frame = tk.Frame(self.root)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self.log_area = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, state=tk.DISABLED, font=("Consolas", 10))
        self.log_area.pack(fill=tk.BOTH, expand=True)
    
    def log(self, message):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        self.logs.append(log_entry)
        
        self.log_area.config(state=tk.NORMAL)
        self.log_area.insert(tk.END, log_entry + "\n")
        self.log_area.see(tk.END)
        self.log_area.config(state=tk.DISABLED)
    
    def start_bot(self):
        if self.is_running:
            return
        self.is_running = True
        self.session_start_time = datetime.now()
        self.total_price_changes = 0
        self.stop_event.clear()
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.status_label.config(text="Status: Running", fg="#00ff00" if self.dark_mode else "green")
        
        # Reset RL session stats
        self.rl_stats = {'correct': 0, 'wrong': 0, 'total': 0}
        self.pending_prediction = None
        self.prediction_wait_count = 0
        self.rl_prediction_label.config(text="Learning...", fg="gray")
        self.session_accuracy_label.config(text="--")
        
        # Load historical data if available
        self.log("📁 Loading historical data...")
        self.load_historical_data()
        if len(self.price_history) > 0:
            self.log(f"📊 Loaded {len(self.price_history)} historical price records")
        
        # Fetch external market data
        self.fetch_external_data()
        self.get_market_status()
        
        self.bot_thread = threading.Thread(target=self.run_bot, daemon=True)
        self.bot_thread.start()
    
    def stop_bot(self):
        self.stop_event.set()
        self.stop_btn.config(state=tk.DISABLED)
        self.status_label.config(text="Status: Stopping...", fg="orange")
        
        # Save RL model and stats
        self.save_model()
        self.save_all_time_stats()
        
        # Calculate session summary
        session_summary = self.get_session_summary()
        
        # Close driver in a separate thread to avoid UI freeze
        def cleanup():
            with self.driver_lock:
                if self.driver:
                    try:
                        self.driver.quit()
                    except:
                        pass
                    self.driver = None
            self.is_running = False
            self.root.after(0, lambda: self.start_btn.config(state=tk.NORMAL))
            self.root.after(0, lambda: self.status_label.config(text="Status: Stopped", fg="red"))
            self.root.after(0, lambda: self.log("Bot stopped."))
            if session_summary:
                self.root.after(0, lambda s=session_summary: self.log(s))
        
        threading.Thread(target=cleanup, daemon=True).start()
    
    def get_session_summary(self):
        """Generate session summary stats"""
        if not self.session_start_time:
            return None
        
        duration = datetime.now() - self.session_start_time
        hours, remainder = divmod(int(duration.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)
        
        summary_parts = [f"\n{'='*40}", "SESSION SUMMARY"]
        summary_parts.append(f"Duration: {hours}h {minutes}m {seconds}s")
        summary_parts.append(f"Total readings: {len(self.price_history)}")
        summary_parts.append(f"Price changes: {self.total_price_changes}")
        
        if self.min_price and self.max_price:
            summary_parts.append(f"Min price: ₹{self.min_price}")
            summary_parts.append(f"Max price: ₹{self.max_price}")
            summary_parts.append(f"Range: ₹{self.max_price - self.min_price:.2f}")
        
        if len(self.price_history) > 0:
            avg_price = sum(self.price_history) / len(self.price_history)
            summary_parts.append(f"Avg price: ₹{avg_price:.2f}")
        
        # RL Model stats
        summary_parts.append(f"\n--- AI Prediction Stats ---")
        if self.rl_stats['total'] > 0:
            session_acc = (self.rl_stats['correct'] / self.rl_stats['total']) * 100
            summary_parts.append(f"Session: {self.rl_stats['correct']}/{self.rl_stats['total']} ({session_acc:.1f}%)")
        if self.all_time_stats['total'] > 0:
            alltime_acc = (self.all_time_stats['correct'] / self.all_time_stats['total']) * 100
            summary_parts.append(f"All-Time: {self.all_time_stats['correct']}/{self.all_time_stats['total']} ({alltime_acc:.1f}%)")
        
        summary_parts.append('='*40)
        return '\n'.join(summary_parts)
    
    def download_logs(self):
        if len(self.logs) == 0:
            messagebox.showinfo("Info", "No logs to download.")
            return
        
        filepath = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            initialfile=f"gold_bot_logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        )
        
        if filepath:
            try:
                with open(filepath, "w", encoding="utf-8") as f:
                    for log_entry in self.logs:
                        f.write(log_entry + "\n")
                messagebox.showinfo("Success", f"Logs saved to:\n{filepath}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save logs:\n{str(e)}")
    
    def export_csv(self):
        """Export price history to CSV file"""
        if len(self.price_history) == 0:
            messagebox.showinfo("Info", "No price data to export.")
            return
        
        filepath = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile=f"gold_prices_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        
        if filepath:
            try:
                with open(filepath, "w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(["Timestamp", "Price (INR/g)"])
                    for t, p in zip(self.time_history, self.price_history):
                        writer.writerow([t.strftime("%Y-%m-%d %H:%M:%S"), p])
                messagebox.showinfo("Success", f"CSV exported to:\n{filepath}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to export CSV:\n{str(e)}")
    
    def toggle_theme(self):
        """Toggle between dark and light mode"""
        self.dark_mode = not self.dark_mode
        self.current_theme = DARK_THEME if self.dark_mode else LIGHT_THEME
        self.theme_btn.config(text="☼ Light Mode" if self.dark_mode else "☽ Dark Mode")
        self.apply_theme()
    
    def apply_theme(self):
        """Apply current theme to all widgets"""
        theme = self.current_theme
        
        # Root window
        self.root.configure(bg=theme['bg'])
        
        # Apply to all frames and labels recursively
        def apply_to_widget(widget):
            widget_type = widget.winfo_class()
            try:
                if widget_type == 'Frame':
                    widget.configure(bg=theme['bg'])
                elif widget_type == 'Label':
                    # Preserve special colors for status/price labels
                    current_fg = str(widget.cget('fg'))
                    if current_fg in ['red', 'green', 'blue', 'orange', '#00ff00', '#ff0000']:
                        widget.configure(bg=theme['bg'])
                    else:
                        widget.configure(bg=theme['bg'], fg=theme['fg'])
                elif widget_type == 'Button':
                    widget.configure(bg=theme['btn_bg'], fg=theme['btn_fg'], 
                                   activebackground=theme['accent'], activeforeground='white')
                elif widget_type == 'Text' or widget_type == 'TScrolledText':
                    widget.configure(bg=theme['text_bg'], fg=theme['text_fg'],
                                   insertbackground=theme['fg'])
            except tk.TclError:
                pass
            
            for child in widget.winfo_children():
                apply_to_widget(child)
        
        apply_to_widget(self.root)
        
        # Special handling for scrolled text
        try:
            self.log_area.configure(bg=theme['text_bg'], fg=theme['text_fg'])
        except:
            pass
    
    # ==================== REINFORCEMENT LEARNING MODEL ====================
    
    def get_model_path(self):
        """Get path to save/load model weights"""
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "rl_model.json")
    
    def get_stats_path(self):
        """Get path to save/load all-time stats"""
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "rl_stats.json")
    
    def get_ensemble_path(self):
        """Get path to save/load ensemble models"""
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "ensemble_models.json")
    
    def get_calibration_path(self):
        """Get path to save/load confidence calibration"""
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "calibration.json")
    
    # ---------- PyTorch Neural Network ----------
    
    def create_pytorch_model(self):
        """Create PyTorch neural network model"""
        if not PYTORCH_AVAILABLE:
            return None
        
        class GoldPriceNet(nn.Module):
            def __init__(self, input_size=20):  # 17 features + 3 pattern features
                super(GoldPriceNet, self).__init__()
                self.fc1 = nn.Linear(input_size, 64)
                self.fc2 = nn.Linear(64, 32)
                self.fc3 = nn.Linear(32, 16)
                self.fc4 = nn.Linear(16, 1)
                self.dropout = nn.Dropout(0.2)
                self.relu = nn.ReLU()
                self.tanh = nn.Tanh()
                
            def forward(self, x):
                x = self.relu(self.fc1(x))
                x = self.dropout(x)
                x = self.relu(self.fc2(x))
                x = self.dropout(x)
                x = self.relu(self.fc3(x))
                x = self.tanh(self.fc4(x))
                return x
        
        model = GoldPriceNet().to(DEVICE)
        return model
    
    def load_or_create_pytorch_model(self):
        """Load existing PyTorch model or create new one"""
        if not PYTORCH_AVAILABLE:
            return None
        
        model = self.create_pytorch_model()
        if model is None:
            return None
        
        model_path = self.get_model_path().replace('.json', '_pytorch.pth')
        
        if os.path.exists(model_path):
            try:
                model.load_state_dict(torch.load(model_path, map_location=DEVICE))
                print("Loaded existing PyTorch model")
            except Exception as e:
                print(f"Could not load model, creating new: {e}")
        
        self.optimizer = optim.Adam(model.parameters(), lr=0.001)
        self.criterion = nn.MSELoss()
        return model
    
    def save_pytorch_model(self):
        """Save PyTorch model to disk"""
        if not PYTORCH_AVAILABLE or self.pytorch_model is None:
            return
        
        try:
            model_path = self.get_model_path().replace('.json', '_pytorch.pth')
            torch.save(self.pytorch_model.state_dict(), model_path)
        except Exception as e:
            print(f"Error saving PyTorch model: {e}")
    
    def pytorch_predict(self, features):
        """Make prediction using PyTorch model"""
        if not PYTORCH_AVAILABLE or self.pytorch_model is None:
            return 0.0
        
        self.pytorch_model.eval()
        with torch.no_grad():
            x = torch.tensor([features], dtype=torch.float32).to(DEVICE)
            output = self.pytorch_model(x)
            return output.item()
    
    def pytorch_train(self, features, target):
        """Train PyTorch model on single sample"""
        if not PYTORCH_AVAILABLE or self.pytorch_model is None:
            return
        if self.optimizer is None or self.criterion is None:
            return
        
        self.pytorch_model.train()
        x = torch.tensor([features], dtype=torch.float32).to(DEVICE)
        y = torch.tensor([[target]], dtype=torch.float32).to(DEVICE)
        
        self.optimizer.zero_grad()
        output = self.pytorch_model(x)
        loss = self.criterion(output, y)
        loss.backward()
        self.optimizer.step()
    
    def pytorch_train_batch(self, batch):
        """Train PyTorch model on batch of experiences"""
        if not PYTORCH_AVAILABLE or self.pytorch_model is None or len(batch) < 2:
            return
        if self.optimizer is None or self.criterion is None:
            return
        
        self.pytorch_model.train()
        
        # Feature names for converting dict to list
        feature_names = ['momentum_1', 'momentum_3', 'momentum_5', 'momentum_10',
                        'rsi', 'ema_cross', 'volatility', 'price_vs_avg',
                        'trend_strength', 'macd', 'support_dist', 'resistance_dist',
                        'hour', 'minute', 'day_of_week', 'market_session', 'usd_inr_change',
                        'pattern_double_top', 'pattern_double_bottom', 'pattern_trend']
        
        features_list = []
        targets_list = []
        
        for exp in batch:
            # Convert dict to list if needed
            features = exp['features']
            if isinstance(features, dict):
                features = [features.get(name, 0) for name in feature_names]
            features_list.append(features)
            targets_list.append([1.0 if exp['actual'] == 'RISE' else -1.0])
        
        x = torch.tensor(features_list, dtype=torch.float32).to(DEVICE)
        y = torch.tensor(targets_list, dtype=torch.float32).to(DEVICE)
        
        self.optimizer.zero_grad()
        output = self.pytorch_model(x)
        loss = self.criterion(output, y)
        loss.backward()
        self.optimizer.step()
    
    # ---------- Pattern Recognition ----------
    
    def detect_patterns(self, prices):
        """Detect chart patterns in price history"""
        if len(prices) < 20:
            return {'double_top': 0.0, 'double_bottom': 0.0, 'trend': 0.0}
        
        prices = list(prices)[-50:]  # Use last 50 prices
        patterns: dict[str, float] = {'double_top': 0.0, 'double_bottom': 0.0, 'trend': 0.0}
        
        # Find local maxima and minima
        maxima = []
        minima = []
        
        for i in range(2, len(prices) - 2):
            if prices[i] > prices[i-1] and prices[i] > prices[i-2] and \
               prices[i] > prices[i+1] and prices[i] > prices[i+2]:
                maxima.append((i, prices[i]))
            if prices[i] < prices[i-1] and prices[i] < prices[i-2] and \
               prices[i] < prices[i+1] and prices[i] < prices[i+2]:
                minima.append((i, prices[i]))
        
        # Double Top Detection (bearish signal)
        if len(maxima) >= 2:
            last_two_peaks = maxima[-2:]
            peak_diff = abs(last_two_peaks[0][1] - last_two_peaks[1][1])
            avg_peak = (last_two_peaks[0][1] + last_two_peaks[1][1]) / 2
            if peak_diff / avg_peak < 0.005:  # Peaks within 0.5%
                patterns['double_top'] = -1  # Bearish
        
        # Double Bottom Detection (bullish signal)
        if len(minima) >= 2:
            last_two_troughs = minima[-2:]
            trough_diff = abs(last_two_troughs[0][1] - last_two_troughs[1][1])
            avg_trough = (last_two_troughs[0][1] + last_two_troughs[1][1]) / 2
            if trough_diff / avg_trough < 0.005:  # Troughs within 0.5%
                patterns['double_bottom'] = 1  # Bullish
        
        # Trend Detection using linear regression
        n = len(prices)
        x_mean = (n - 1) / 2
        y_mean = sum(prices) / n
        
        numerator = sum((i - x_mean) * (prices[i] - y_mean) for i in range(n))
        denominator = sum((i - x_mean) ** 2 for i in range(n))
        
        if denominator > 0:
            slope = numerator / denominator
            # Normalize slope
            patterns['trend'] = float(max(-1, min(1, slope * 100)))
        
        return patterns
    
    def detect_support_resistance_levels(self, prices):
        """Detect support and resistance levels"""
        if len(prices) < 20:
            return []
        
        prices = list(prices)
        levels = []
        
        # Find price clusters (areas where price reversed multiple times)
        price_counts = {}
        tolerance = (max(prices) - min(prices)) * 0.01  # 1% tolerance
        
        for price in prices:
            rounded = round(price / tolerance) * tolerance
            price_counts[rounded] = price_counts.get(rounded, 0) + 1
        
        # Levels with 3+ touches are significant
        for level, count in price_counts.items():
            if count >= 3:
                levels.append(level)
        
        return sorted(levels)
    
    # ---------- Legacy Neural Network (Fallback) ----------
    
    def tanh(self, x):
        """Tanh activation function"""
        return math.tanh(x)
    
    def create_neural_network(self, seed=None):
        """Create a small neural network (fallback if PyTorch unavailable)"""
        if seed is not None:
            random.seed(seed)
        
        def xavier_init(fan_in, fan_out):
            limit = math.sqrt(6 / (fan_in + fan_out))
            return random.uniform(-limit, limit)
        
        nn = {
            'w1': [[xavier_init(20, 10) for _ in range(20)] for _ in range(10)],
            'b1': [0.0 for _ in range(10)],
            'w2': [[xavier_init(10, 5) for _ in range(10)] for _ in range(5)],
            'b2': [0.0 for _ in range(5)],
            'w3': [[xavier_init(5, 1) for _ in range(5)]],
            'b3': [0.0],
            'learning_rate': 0.01,
            'version': 4
        }
        
        random.seed()
        return nn
    
    def forward_pass(self, nn, features):
        """Forward pass through legacy neural network"""
        x = features if isinstance(features, list) else list(features.values())
        
        # Pad to 20 features
        while len(x) < 20:
            x.append(0)
        x = x[:20]
        
        # Layer 1
        h1 = []
        for i in range(len(nn['w1'])):
            z = sum(w * inp for w, inp in zip(nn['w1'][i], x)) + nn['b1'][i]
            h1.append(self.tanh(z))
        
        # Layer 2
        h2 = []
        for i in range(len(nn['w2'])):
            z = sum(w * inp for w, inp in zip(nn['w2'][i], h1)) + nn['b2'][i]
            h2.append(self.tanh(z))
        
        # Output
        z = sum(w * inp for w, inp in zip(nn['w3'][0], h2)) + nn['b3'][0]
        output = self.tanh(z)
        
        return output, {'x': x, 'h1': h1, 'h2': h2}
    
    def backpropagate(self, nn, features, target, activations):
        """Backpropagation for legacy neural network"""
        lr = nn['learning_rate']
        x, h1, h2 = activations['x'], activations['h1'], activations['h2']
        
        # Output gradient
        z3 = sum(w * inp for w, inp in zip(nn['w3'][0], h2)) + nn['b3'][0]
        output = self.tanh(z3)
        d_output = (target - output) * (1 - output ** 2)
        
        # Update layer 3
        for j in range(len(h2)):
            nn['w3'][0][j] += lr * d_output * h2[j]
        nn['b3'][0] += lr * d_output
        
        # Hidden layer 2 gradients
        d_h2 = [d_output * nn['w3'][0][j] * (1 - h2[j] ** 2) for j in range(len(h2))]
        
        for i in range(len(nn['w2'])):
            for j in range(len(h1)):
                nn['w2'][i][j] += lr * d_h2[i] * h1[j]
            nn['b2'][i] += lr * d_h2[i]
        
        # Hidden layer 1 gradients
        d_h1 = []
        for j in range(len(h1)):
            d = sum(d_h2[i] * nn['w2'][i][j] for i in range(len(d_h2))) * (1 - h1[j] ** 2)
            d_h1.append(d)
        
        for i in range(len(nn['w1'])):
            for j in range(len(x)):
                nn['w1'][i][j] += lr * d_h1[i] * x[j]
            nn['b1'][i] += lr * d_h1[i]
    
    # ---------- Model Persistence ----------
    
    def load_or_create_model(self):
        """Load existing model or create new neural network"""
        model_path = self.get_model_path()
        if os.path.exists(model_path):
            try:
                with open(model_path, 'r') as f:
                    loaded = json.load(f)
                    if loaded.get('version', 1) >= 4:
                        return loaded
            except:
                pass
        return self.create_neural_network(seed=42)
    
    def load_or_create_ensemble(self):
        """Load or create 3 neural networks for ensemble"""
        path = self.get_ensemble_path()
        if os.path.exists(path):
            try:
                with open(path, 'r') as f:
                    loaded = json.load(f)
                    if len(loaded) == 3 and all(nn.get('version', 1) >= 4 for nn in loaded):
                        return loaded
            except:
                pass
        return [self.create_neural_network(seed=i*100+42) for i in range(3)]
    
    def save_model(self):
        """Save all models to disk"""
        try:
            with open(self.get_model_path(), 'w') as f:
                json.dump(self.rl_model, f)
            with open(self.get_ensemble_path(), 'w') as f:
                json.dump(self.ensemble_models, f)
        except Exception as e:
            self.log(f"Warning: Could not save model: {e}")
    
    def load_all_time_stats(self):
        """Load all-time prediction statistics"""
        stats_path = self.get_stats_path()
        if os.path.exists(stats_path):
            try:
                with open(stats_path, 'r') as f:
                    return json.load(f)
            except:
                pass
        return {'correct': 0, 'wrong': 0, 'total': 0}
    
    def save_all_time_stats(self):
        """Save all-time stats to disk"""
        try:
            with open(self.get_stats_path(), 'w') as f:
                json.dump(self.all_time_stats, f, indent=2)
        except:
            pass
    
    # ---------- Experience Replay ----------
    
    def load_experience_buffer(self):
        """Load experience replay buffer from disk"""
        if os.path.exists(self.experience_path):
            try:
                with open(self.experience_path, 'r') as f:
                    data = json.load(f)
                    self.experience_buffer = deque(data, maxlen=500)
            except:
                pass
    
    def save_experience_buffer(self):
        """Save experience replay buffer to disk"""
        try:
            with open(self.experience_path, 'w') as f:
                json.dump(list(self.experience_buffer), f)
        except:
            pass
    
    def add_experience(self, features, prediction, actual, reward):
        """Add an experience to the replay buffer"""
        self.experience_buffer.append({
            'features': features,
            'prediction': prediction,
            'actual': actual,
            'reward': reward
        })
    
    def replay_experience(self, batch_size=10):
        """Learn from random past experiences"""
        if len(self.experience_buffer) < batch_size:
            return
        
        batch = random.sample(list(self.experience_buffer), batch_size)
        
        for exp in batch:
            features = exp['features']
            target = 1.0 if exp['actual'] == 'RISE' else -1.0
            
            # Update main model
            output, activations = self.forward_pass(self.rl_model, features)
            self.backpropagate(self.rl_model, features, target, activations)
            
            # Update ensemble models
            for nn in self.ensemble_models:
                output, activations = self.forward_pass(nn, features)
                self.backpropagate(nn, features, target, activations)
    
    # ---------- Confidence Calibration ----------
    
    def load_confidence_calibration(self):
        """Load confidence calibration data"""
        path = self.get_calibration_path()
        if os.path.exists(path):
            try:
                with open(path, 'r') as f:
                    loaded = json.load(f)
                    # Convert string keys back to int
                    self.confidence_bins = {int(k): v for k, v in loaded.items()}
            except:
                pass
    
    def save_confidence_calibration(self):
        """Save confidence calibration data"""
        try:
            with open(self.get_calibration_path(), 'w') as f:
                json.dump(self.confidence_bins, f)
        except:
            pass
    
    def update_calibration(self, confidence, is_correct):
        """Update confidence calibration based on outcome"""
        bin_idx = min(90, (confidence // 10) * 10)
        self.confidence_bins[bin_idx]['total'] += 1
        if is_correct:
            self.confidence_bins[bin_idx]['correct'] += 1
    
    def get_calibrated_confidence(self, raw_confidence):
        """Get calibrated confidence based on historical accuracy"""
        bin_idx = min(90, (raw_confidence // 10) * 10)
        bin_data = self.confidence_bins.get(bin_idx, {'correct': 0, 'total': 0})
        
        if bin_data['total'] >= 5:  # Need at least 5 samples
            actual_accuracy = (bin_data['correct'] / bin_data['total']) * 100
            # Blend raw and calibrated
            return int(0.3 * raw_confidence + 0.7 * actual_accuracy)
        return raw_confidence
    
    # ---------- Feature Extraction (Enhanced) ----------
    
    def extract_features(self, prices):
        """Extract enhanced features from price history for neural network"""
        if len(prices) < 15:
            return None
        
        prices = list(prices)
        features = {}
        
        # Momentum features (normalized price changes)
        avg_price = sum(prices[-20:]) / min(20, len(prices))
        
        # Multiple momentum timeframes
        features['momentum_1'] = (prices[-1] - prices[-2]) / avg_price * 100 if len(prices) >= 2 else 0
        features['momentum_3'] = (prices[-1] - prices[-4]) / avg_price * 100 if len(prices) >= 4 else 0
        features['momentum_5'] = (prices[-1] - prices[-6]) / avg_price * 100 if len(prices) >= 6 else 0
        features['momentum_10'] = (prices[-1] - prices[-11]) / avg_price * 100 if len(prices) >= 11 else 0
        
        # RSI (normalized to -1 to 1)
        rsi = self.calculate_rsi(prices, min(14, len(prices) - 1))
        features['rsi'] = (rsi - 50) / 50
        
        # EMA crossover
        ema_short = self.calculate_ema(prices, 5)
        ema_long = self.calculate_ema(prices, 12)
        if ema_short and ema_long and ema_long > 0:
            features['ema_cross'] = (ema_short - ema_long) / ema_long * 100
        else:
            features['ema_cross'] = 0
        
        # Volatility
        volatility = self.calculate_volatility(prices[-20:])
        features['volatility'] = min(volatility, 2.0) / 2.0  # Normalize to 0-1
        
        # Price vs average
        sma_20 = sum(prices[-20:]) / min(20, len(prices))
        features['price_vs_avg'] = (prices[-1] - sma_20) / sma_20 * 100
        
        # Trend strength
        if len(prices) >= 10:
            changes = [1 if prices[i] > prices[i-1] else -1 for i in range(-9, 0)]
            features['trend_strength'] = sum(changes) / 9
        else:
            features['trend_strength'] = 0
        
        # MACD-like indicator
        ema_12 = self.calculate_ema(prices, 12)
        ema_26 = self.calculate_ema(prices, min(26, len(prices)))
        if ema_12 and ema_26:
            features['macd'] = (ema_12 - ema_26) / avg_price * 100
        else:
            features['macd'] = 0
        
        # Support/Resistance distance
        recent_min = min(prices[-30:]) if len(prices) >= 30 else min(prices)
        recent_max = max(prices[-30:]) if len(prices) >= 30 else max(prices)
        price_range = recent_max - recent_min if recent_max > recent_min else 1
        features['support_dist'] = (prices[-1] - recent_min) / price_range  # 0 = at support, 1 = at resistance
        features['resistance_dist'] = (recent_max - prices[-1]) / price_range
        
        # ===== TIME-OF-DAY FEATURES (NEW) =====
        now = datetime.now()
        
        # Hour of day (normalized to -1 to 1, where 0 = noon)
        features['hour'] = (now.hour - 12) / 12
        
        # Minute of hour (normalized to 0-1)
        features['minute'] = now.minute / 60
        
        # Day of week (normalized: -1 = Monday, 1 = Sunday)
        features['day_of_week'] = (now.weekday() - 3) / 3
        
        # Market session indicator (important for volatility patterns)
        # India market active: 1, US overlap: 0.5, off-hours: -1
        if self.market_status == 'us_active':
            features['market_session'] = 0.5  # US/India overlap - high volatility
        elif self.market_status == 'india_open':
            features['market_session'] = 1.0  # India market hours
        elif self.market_status == 'weekend':
            features['market_session'] = -1.0  # Weekend - low activity
        else:
            features['market_session'] = -0.5  # Off hours
        
        # ===== EXTERNAL DATA FEATURES (NEW) =====
        # USD/INR rate change (if available)
        if self.usd_inr_rate and hasattr(self, 'prev_usd_inr'):
            usd_change = (self.usd_inr_rate - self.prev_usd_inr) / self.prev_usd_inr * 100
            features['usd_inr_change'] = max(-1, min(1, usd_change))  # Clamp to -1, 1
        else:
            features['usd_inr_change'] = 0
        self.prev_usd_inr = self.usd_inr_rate if self.usd_inr_rate else getattr(self, 'prev_usd_inr', 83.5)
        
        # ===== PATTERN RECOGNITION FEATURES =====
        patterns = self.detect_patterns(prices)
        features['pattern_double_top'] = patterns['double_top']
        features['pattern_double_bottom'] = patterns['double_bottom']
        features['pattern_trend'] = patterns['trend']
        
        return features
    
    # ---------- Ensemble Prediction ----------
    
    def ensemble_predict(self, features):
        """Get prediction from ensemble of neural networks (PyTorch primary)"""
        if features is None:
            return 'WAIT', 0, 0
        
        predictions = []
        
        # Convert features dict to list for models
        feature_names = ['momentum_1', 'momentum_3', 'momentum_5', 'momentum_10',
                        'rsi', 'ema_cross', 'volatility', 'price_vs_avg',
                        'trend_strength', 'macd', 'support_dist', 'resistance_dist',
                        'hour', 'minute', 'day_of_week', 'market_session', 'usd_inr_change',
                        'pattern_double_top', 'pattern_double_bottom', 'pattern_trend']
        feature_list = [features.get(name, 0) for name in feature_names]
        
        # Primary: PyTorch model prediction (CUDA accelerated)
        if PYTORCH_AVAILABLE and self.pytorch_model is not None:
            pytorch_pred = self.pytorch_predict(feature_list)
            predictions.append(pytorch_pred)
            # PyTorch gets more weight (equivalent to 2 models)
            predictions.append(pytorch_pred)
        
        # Legacy models as fallback/ensemble members
        output_main, _ = self.forward_pass(self.rl_model, features)
        predictions.append(output_main)
        
        # Get predictions from ensemble
        for nn in self.ensemble_models:
            output, _ = self.forward_pass(nn, features)
            predictions.append(output)
        
        # Average all predictions
        avg_output = sum(predictions) / len(predictions)
        
        # Calculate agreement (for confidence)
        same_direction = sum(1 for p in predictions if (p > 0) == (avg_output > 0))
        agreement = same_direction / len(predictions)
        
        # Raw confidence from output magnitude and agreement
        raw_confidence = int(min(95, abs(avg_output) * 50 + agreement * 40))
        
        # Get calibrated confidence
        calibrated_confidence = self.get_calibrated_confidence(raw_confidence)
        
        if avg_output > 0:
            return 'RISE', calibrated_confidence, avg_output
        else:
            return 'FALL', calibrated_confidence, avg_output
    
    # ---------- Main Prediction Methods ----------
    
    def make_rl_prediction(self):
        """Make a new RL prediction using ensemble"""
        if len(self.price_history) < 15:
            return
        
        features = self.extract_features(self.price_history)
        if features is None:
            return
        
        prediction, confidence, raw_score = self.ensemble_predict(features)
        
        if prediction == 'WAIT':
            return
        
        # Store prediction for verification
        self.pending_prediction = {
            'prediction': prediction,
            'price_at_prediction': list(self.price_history)[-1],
            'features': features.copy(),
            'confidence': confidence,
            'time': datetime.now()
        }
        self.prediction_wait_count = 0
        
        # Alert on high-confidence predictions
        if confidence >= 70:
            self.high_confidence_alert(prediction, confidence)
        
        # Update UI
        self.update_rl_display(prediction, confidence)
    
    def high_confidence_alert(self, prediction, confidence):
        """Alert user on high-confidence prediction"""
        direction = "↑ RISING" if prediction == 'RISE' else "↓ FALLING"
        self.log(f"🔔 HIGH CONFIDENCE ({confidence}%): Price likely {direction}")
        
        # Sound alert
        if prediction == 'RISE':
            self.beep_async(800, 200)  # Short high beep
            self.root.after(250, lambda: self.beep_async(1000, 200))
        else:
            self.beep_async(600, 200)  # Short low beep
            self.root.after(250, lambda: self.beep_async(400, 200))
    
    def verify_prediction(self):
        """Check if previous prediction was correct after N readings"""
        if self.pending_prediction is None:
            return
        
        self.prediction_wait_count += 1
        
        # Wait for configured number of readings before verifying (default: 15)
        if self.prediction_wait_count < self.prediction_verification_wait:
            return
        
        current_price = list(self.price_history)[-1]
        pred_price = self.pending_prediction['price_at_prediction']
        predicted = self.pending_prediction['prediction']
        features = self.pending_prediction['features']
        pred_confidence = self.pending_prediction['confidence']
        
        # Determine actual direction
        price_change = current_price - pred_price
        if abs(price_change) < 0.01:  # Too small to judge
            self.pending_prediction = None
            return
        
        actual_direction = 'RISE' if price_change > 0 else 'FALL'
        
        # Check if prediction was correct
        is_correct = (predicted == actual_direction)
        
        # Better reward shaping: proportional to price change magnitude
        change_magnitude = abs(price_change)
        if is_correct:
            reward = 1.0 + min(change_magnitude * 0.1, 1.0)  # Bonus for catching big moves
        else:
            # Higher penalty for confident wrong predictions
            penalty_multiplier = 1.0 + (pred_confidence / 100) * 0.5
            reward = -(1.0 + min(change_magnitude * 0.1, 1.0)) * penalty_multiplier
        
        # Update statistics
        self.rl_stats['total'] += 1
        self.all_time_stats['total'] += 1
        
        if is_correct:
            self.rl_stats['correct'] += 1
            self.all_time_stats['correct'] += 1
            result_text = "✓"
        else:
            self.rl_stats['wrong'] += 1
            self.all_time_stats['wrong'] += 1
            result_text = "✗"
        
        # Update confidence calibration
        self.update_calibration(pred_confidence, is_correct)
        
        # Add to experience replay buffer
        self.add_experience(features, predicted, actual_direction, reward)
        
        # Convert features to list for training
        feature_names = ['momentum_1', 'momentum_3', 'momentum_5', 'momentum_10',
                        'rsi', 'ema_cross', 'volatility', 'price_vs_avg',
                        'trend_strength', 'macd', 'support_dist', 'resistance_dist',
                        'hour', 'minute', 'day_of_week', 'market_session', 'usd_inr_change',
                        'pattern_double_top', 'pattern_double_bottom', 'pattern_trend']
        feature_list = [features.get(name, 0) for name in feature_names]
        target = 1.0 if actual_direction == 'RISE' else -1.0
        
        # Train PyTorch model (primary)
        if PYTORCH_AVAILABLE and self.pytorch_model is not None:
            self.pytorch_train(feature_list, target)
        
        # Update legacy neural network with this experience
        output, activations = self.forward_pass(self.rl_model, features)
        self.backpropagate(self.rl_model, features, target, activations)
        
        # Update ensemble models
        for nn in self.ensemble_models:
            output, activations = self.forward_pass(nn, features)
            self.backpropagate(nn, features, target, activations)
        
        # Periodically replay past experiences (including PyTorch batch training)
        if self.all_time_stats['total'] % 5 == 0:
            self.replay_experience(batch_size=10)
            # Batch train PyTorch on recent experiences
            if PYTORCH_AVAILABLE and self.pytorch_model is not None:
                recent_experiences = list(self.experience_buffer)[-20:]
                if recent_experiences:
                    self.pytorch_train_batch(recent_experiences)
        
        # Log result
        change_str = f"+₹{price_change:.2f}" if price_change > 0 else f"₹{price_change:.2f}"
        self.log(f"RL {result_text} Predicted: {predicted}, Actual: {actual_direction} ({change_str})")
        
        # Update accuracy display
        self.update_accuracy_display()
        
        # Save periodically
        if self.all_time_stats['total'] % 10 == 0:
            self.save_all_time_stats()
            self.save_model()
            self.save_experience_buffer()
            self.save_confidence_calibration()
            # Save PyTorch model
            if PYTORCH_AVAILABLE:
                self.save_pytorch_model()
        
        # Clear pending prediction and make new one
        self.pending_prediction = None
        self.make_rl_prediction()
    
    def update_rl_display(self, prediction, confidence):
        """Update the RL prediction display"""
        if prediction == 'RISE':
            color = "#ff4444" if self.dark_mode else "red"
            if confidence >= 70:
                self.rl_prediction_label.config(text=f"↑↑ RISE ({confidence}%) 🔥", fg=color)
            else:
                self.rl_prediction_label.config(text=f"↑ RISE ({confidence}%)", fg=color)
        elif prediction == 'FALL':
            color = "#44ff44" if self.dark_mode else "green"
            if confidence >= 70:
                self.rl_prediction_label.config(text=f"↓↓ FALL ({confidence}%) 🔥", fg=color)
            else:
                self.rl_prediction_label.config(text=f"↓ FALL ({confidence}%)", fg=color)
        else:
            self.rl_prediction_label.config(text="Learning...", fg="gray")
    
    def update_accuracy_display(self):
        """Update accuracy labels"""
        # Session accuracy
        if self.rl_stats['total'] > 0:
            session_acc = (self.rl_stats['correct'] / self.rl_stats['total']) * 100
            acc_color = self.get_accuracy_color(session_acc)
            self.session_accuracy_label.config(
                text=f"{session_acc:.1f}% ({self.rl_stats['correct']}/{self.rl_stats['total']})",
                fg=acc_color
            )
        
        # All-time accuracy
        if self.all_time_stats['total'] > 0:
            alltime_acc = (self.all_time_stats['correct'] / self.all_time_stats['total']) * 100
            acc_color = self.get_accuracy_color(alltime_acc)
            self.alltime_accuracy_label.config(
                text=f"{alltime_acc:.1f}% ({self.all_time_stats['total']})",
                fg=acc_color
            )
    
    def get_accuracy_color(self, accuracy):
        """Get color based on accuracy level"""
        if accuracy >= 60:
            return "#00ff00" if self.dark_mode else "green"
        elif accuracy >= 50:
            return "orange"
        else:
            return "#ff4444" if self.dark_mode else "red"
    
    # ==================== END REINFORCEMENT LEARNING ====================

    def calculate_ema(self, prices, period):
        """Calculate Exponential Moving Average"""
        if len(prices) < period:
            return None
        
        multiplier = 2 / (period + 1)
        ema = sum(prices[:period]) / period  # Start with SMA
        
        for price in prices[period:]:
            ema = (price - ema) * multiplier + ema
        
        return ema
    
    def calculate_rsi(self, prices, period=14):
        """Calculate Relative Strength Index (0-100)"""
        if len(prices) < period + 1:
            return 50  # Neutral
        
        changes = [prices[i] - prices[i-1] for i in range(1, len(prices))]
        recent_changes = changes[-(period):]
        
        gains = [c for c in recent_changes if c > 0]
        losses = [-c for c in recent_changes if c < 0]
        
        avg_gain = sum(gains) / period if gains else 0
        avg_loss = sum(losses) / period if losses else 0
        
        if avg_loss == 0:
            return 100 if avg_gain > 0 else 50
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    def calculate_volatility(self, prices):
        """Calculate price volatility (standard deviation as % of mean)"""
        if len(prices) < 2:
            return 0
        
        mean = sum(prices) / len(prices)
        variance = sum((p - mean) ** 2 for p in prices) / len(prices)
        std_dev = variance ** 0.5
        
        return (std_dev / mean) * 100 if mean > 0 else 0
    
    def calculate_momentum(self, prices, period=5):
        """Calculate momentum (rate of change)"""
        if len(prices) < period:
            return 0
        
        return ((prices[-1] - prices[-period]) / prices[-period]) * 100
    
    def analyze_market(self):
        """
        Comprehensive market analysis using multiple indicators:
        - EMA crossover (short vs long term)
        - RSI (overbought/oversold)
        - Momentum
        - Volatility
        
        Returns: (signal, trend_text, confidence, volatility_level)
        """
        if len(self.price_history) < 10:
            return "WAIT", "Collecting data...", 0, "--"
        
        prices = list(self.price_history)
        
        # Calculate indicators
        ema_short = self.calculate_ema(prices, 5)   # Fast EMA
        ema_long = self.calculate_ema(prices, 12)   # Slow EMA
        rsi = self.calculate_rsi(prices, min(14, len(prices) - 1))
        momentum = self.calculate_momentum(prices, 5)
        volatility = self.calculate_volatility(prices[-15:])  # Recent volatility
        
        if ema_short is None or ema_long is None:
            return "WAIT", "Calculating...", 0, "--"
        
        # Scoring system (-100 to +100)
        # Positive = Bullish (price likely to rise = SELL opportunity for gold)
        # Negative = Bearish (price likely to fall = BUY opportunity for gold)
        score = 0
        signals = []
        
        # 1. EMA Crossover Analysis (weight: 30%)
        ema_diff_pct = ((ema_short - ema_long) / ema_long) * 100
        if ema_diff_pct > 0.05:
            score += 30
            signals.append("EMA↑")
        elif ema_diff_pct < -0.05:
            score -= 30
            signals.append("EMA↓")
        else:
            signals.append("EMA↔")
        
        # 2. RSI Analysis (weight: 25%)
        if rsi > 70:
            score += 25  # Overbought - likely to fall
            signals.append(f"RSI:{rsi:.0f}↑")
        elif rsi < 30:
            score -= 25  # Oversold - likely to rise
            signals.append(f"RSI:{rsi:.0f}↓")
        elif rsi > 55:
            score += 10
            signals.append(f"RSI:{rsi:.0f}")
        elif rsi < 45:
            score -= 10
            signals.append(f"RSI:{rsi:.0f}")
        else:
            signals.append(f"RSI:{rsi:.0f}")
        
        # 3. Momentum Analysis (weight: 25%)
        if momentum > 0.1:
            score += 25
            signals.append("MOM↑")
        elif momentum < -0.1:
            score -= 25
            signals.append("MOM↓")
        elif momentum > 0.02:
            score += 10
            signals.append("MOM↗")
        elif momentum < -0.02:
            score -= 10
            signals.append("MOM↘")
        else:
            signals.append("MOM↔")
        
        # 4. Price vs Moving Average (weight: 20%)
        current_price = prices[-1]
        sma_10 = sum(prices[-10:]) / 10
        price_vs_sma = ((current_price - sma_10) / sma_10) * 100
        
        if price_vs_sma > 0.1:
            score += 20
        elif price_vs_sma < -0.1:
            score -= 20
        
        # Determine volatility level
        if volatility > 0.3:
            vol_level = "HIGH ⚠"
        elif volatility > 0.15:
            vol_level = "Medium"
        else:
            vol_level = "Low"
        
        # Calculate confidence (reduced when volatility is high)
        base_confidence = min(abs(score), 80)
        if volatility > 0.3:
            confidence = int(base_confidence * 0.6)  # Reduce confidence in high volatility
        elif volatility > 0.15:
            confidence = int(base_confidence * 0.8)
        else:
            confidence = int(base_confidence)
        
        # Determine signal
        # For GOLD: Rising price = SELL, Falling price = BUY
        if score > 40 and confidence > 30:
            signal = "SELL"  # Price rising - good time to sell gold
            trend = f"↑ Bullish ({'+' if score > 0 else ''}{score})"
        elif score < -40 and confidence > 30:
            signal = "BUY"   # Price falling - good time to buy gold
            trend = f"↓ Bearish ({score})"
        elif score > 20:
            signal = "HOLD/SELL"
            trend = f"↗ Slight Bullish (+{score})"
        elif score < -20:
            signal = "HOLD/BUY"
            trend = f"↘ Slight Bearish ({score})"
        else:
            signal = "HOLD"
            trend = f"↔ Neutral ({'+' if score > 0 else ''}{score})"
        
        # Add indicator summary to trend
        trend += f" [{', '.join(signals)}]"
        
        return signal, trend, confidence, vol_level
    
    def update_trend_display(self):
        """Update the trend and analysis indicators"""
        signal, trend, confidence, volatility = self.analyze_market()
        
        # Update trend label
        if "Bullish" in trend:
            trend_color = "#ff4444" if self.dark_mode else "red"
        elif "Bearish" in trend:
            trend_color = "#44ff44" if self.dark_mode else "green"
        else:
            trend_color = "gray"
        
        self.trend_label.config(text=f"Trend: {trend}", fg=trend_color)
        
        # Update signal label
        if signal == "BUY":
            self.signal_label.config(text="▼ BUY", fg="#00ff00" if self.dark_mode else "green")
        elif signal == "SELL":
            self.signal_label.config(text="▲ SELL", fg="#ff4444" if self.dark_mode else "red")
        elif signal == "HOLD/BUY":
            self.signal_label.config(text="▽ HOLD/BUY", fg="#88ff88" if self.dark_mode else "lightgreen")
        elif signal == "HOLD/SELL":
            self.signal_label.config(text="△ HOLD/SELL", fg="#ffaaaa" if self.dark_mode else "salmon")
        elif signal == "WAIT":
            self.signal_label.config(text="⏳ WAIT", fg="gray")
        else:
            self.signal_label.config(text="◆ HOLD", fg="orange")
        
        # Update confidence label
        if confidence >= 60:
            conf_color = "#00ff00" if self.dark_mode else "green"
        elif confidence >= 40:
            conf_color = "orange"
        else:
            conf_color = "gray"
        self.confidence_label.config(text=f"{confidence}%", fg=conf_color)
        
        # Update volatility label
        if "HIGH" in volatility:
            vol_color = "#ff4444" if self.dark_mode else "red"
        elif "Medium" in volatility:
            vol_color = "orange"
        else:
            vol_color = "#44ff44" if self.dark_mode else "green"
        self.volatility_label.config(text=volatility, fg=vol_color)
    
    def update_last_checked(self):
        """Update last checked time display"""
        self.last_checked_time = datetime.now()
        time_str = self.last_checked_time.strftime("%H:%M:%S")
        self.last_checked_label.config(text=f"Last checked: {time_str}")
    
    def show_chart(self):
        """Show simple price history chart with datetime"""
        if not MATPLOTLIB_AVAILABLE:
            messagebox.showinfo("Info", "matplotlib not installed. Run: pip install matplotlib")
            return
        
        if len(self.price_history) < 2:
            messagebox.showinfo("Info", "Not enough price data yet. Wait for more readings.")
            return
        
        # Create chart window
        chart_window = tk.Toplevel(self.root)
        chart_window.title("Gold Price Chart")
        chart_window.geometry("800x450")
        chart_window.configure(bg='#1a1a2e' if self.dark_mode else 'white')
        
        fig = Figure(figsize=(8, 4.5), dpi=100, facecolor='#1a1a2e' if self.dark_mode else 'white')
        ax = fig.add_subplot(111)
        
        # Get data
        times = list(self.time_history)
        prices = list(self.price_history)
        
        # Simple line chart
        line_color = '#00d4ff' if self.dark_mode else '#0066cc'
        ax.plot(times, prices, color=line_color, linewidth=2)
        
        # Style the chart
        ax.set_xlabel('Time', fontsize=10, color='white' if self.dark_mode else 'black')
        ax.set_ylabel('Price (₹/g)', fontsize=10, color='white' if self.dark_mode else 'black')
        ax.set_title('SafeGold Price', fontsize=12, fontweight='bold', color='white' if self.dark_mode else 'black')
        
        # Format x-axis with datetime
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
        ax.xaxis.set_major_locator(mdates.AutoDateLocator())
        fig.autofmt_xdate()  # Rotate date labels
        
        # Grid and styling
        ax.grid(True, alpha=0.2, color='white' if self.dark_mode else 'gray')
        
        if self.dark_mode:
            ax.set_facecolor('#16213e')
            ax.tick_params(colors='white')
            ax.spines['bottom'].set_color('white')
            ax.spines['top'].set_color('white')
            ax.spines['left'].set_color('white')
            ax.spines['right'].set_color('white')
        
        fig.tight_layout()
        
        # Embed in tkinter
        canvas = FigureCanvasTkAgg(fig, master=chart_window)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
    
    def log_price_change(self, rate, should_log):
        """Log price change only when price has changed, and handle alerts"""
        if not should_log:
            return  # Don't log if price hasn't changed
        
        # Update last logged rate
        self.last_logged_rate = rate
        
        # Log the current price
        self.root.after(0, lambda r=rate: self.log(f"Gold rate: ₹ {r} /g"))
        
        # Check user-defined custom alerts (from Alerts Manager)
        self.check_custom_alerts(rate)
    
    def update_current_price(self, rate, prev_rate):
        """Update the current price display with change indicator"""
        self.current_price_label.config(text=f"₹ {rate}")
        
        if prev_rate is not None and prev_rate != rate:
            self.total_price_changes += 1
            change = rate - prev_rate
            if change > 0:
                self.price_change_label.config(text=f"↑ +{change:.2f}", fg="#ff4444" if self.dark_mode else "red")
            else:
                self.price_change_label.config(text=f"↓ {change:.2f}", fg="#44ff44" if self.dark_mode else "green")
        else:
            self.price_change_label.config(text="")
        
        # Update trend and last checked
        self.update_trend_display()
        self.update_last_checked()
        
        # RL: Verify previous prediction and make new one
        if self.pending_prediction:
            self.verify_prediction()
        elif len(self.price_history) >= 10:
            self.make_rl_prediction()
    
    def run_bot(self):
        self.root.after(0, lambda: self.log("Starting bot..."))
        
        # Use webdriver-manager to auto-download correct chromedriver
        if WEBDRIVER_MANAGER_AVAILABLE:
            service = Service(ChromeDriverManager().install())
            self.root.after(0, lambda: self.log("Using auto-downloaded chromedriver"))
        else:
            service = Service("chromedriver.exe")
        
        prefs = {
            "profile.default_content_setting_values.notifications": 2
        }
        options = Options()
        options.add_argument("--start-maximized")
        options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_experimental_option("prefs", prefs)
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument(
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
        )
        
        try:
            self.driver = webdriver.Chrome(options=options, service=service)
            wait = WebDriverWait(self.driver, 15)
            self.root.after(0, lambda: self.log("Browser started successfully."))
            
            # Load the page once
            self.driver.get("https://www.safegold.com/")
            try:
                wait.until(EC.presence_of_element_located((By.XPATH, "/html/body/main/div/section[1]/div[2]/div/div")))
            except Exception:
                self.root.after(0, lambda: self.log("Initial page structure changed. Will use fallback rate fetch if needed."))
            self.last_refresh_time = time.time()
            
            # Skip the initial stale value - wait for dynamic update
            self.root.after(0, lambda: self.log("Page loaded. Waiting for live price..."))
            time.sleep(3)  # Wait for dynamic JavaScript to update the price
            self.root.after(0, lambda: self.log("Monitoring price..."))
            
            while not self.stop_event.is_set():
                try:
                    # Check if we need to refresh (15 same prices OR 5 minutes passed)
                    current_time = time.time()
                    need_refresh = False
                    
                    if self.same_price_count >= 15:
                        self.root.after(0, lambda: self.log("Price unchanged for 15 checks, refreshing..."))
                        need_refresh = True
                        self.same_price_count = 0
                    elif current_time - self.last_refresh_time >= 300:  # 5 minutes = 300 seconds
                        self.root.after(0, lambda: self.log("5 minutes passed, refreshing to keep page active..."))
                        need_refresh = True
                    
                    if need_refresh:
                        self.driver.get("https://www.safegold.com/")
                        try:
                            wait.until(EC.presence_of_element_located((By.XPATH, "/html/body/main/div/section[1]/div[2]/div/div")))
                        except Exception:
                            self.root.after(0, lambda: self.log("Refresh page structure changed. Continuing with fallback fetch."))
                        self.last_refresh_time = time.time()
                        time.sleep(3)  # Wait for dynamic price after refresh
                        # Skip first reading after refresh (it's often stale)
                        try:
                            wait.until(EC.visibility_of_element_located((By.XPATH, '//*[@id="buy-grow-section"]/div[1]/div[2]/div/div[1]/div[1]/p[2]')))
                            time.sleep(0.5)  # Let JS update
                        except Exception:
                            pass
                        continue  # Skip this iteration, next one will have real price
                    
                    # Read price from updated XPath; fallback to API if UI changes.
                    rate, source = self.fetch_gold_rate_selenium_or_api(wait)
                    if rate is None:
                        self.root.after(0, lambda: self.log("Price not loaded from UI or API"))
                        time.sleep(5)
                        continue
                    if source == "api":
                        self.root.after(0, lambda: self.log("Using API fallback for gold rate"))
                    
                    # Reset error count on successful read
                    self.error_count = 0
                    
                    # Store price history for chart
                    self.price_history.append(rate)
                    self.time_history.append(datetime.now())
                    
                    # Save to historical data file
                    self.save_price_to_history(rate)
                    
                    # Periodically fetch external data (every 5 minutes)
                    self.fetch_external_data()
                    self.get_market_status()
                    
                    # Update current price display
                    prev_rate = self.last_rate
                    self.root.after(0, lambda r=rate, p=prev_rate: self.update_current_price(r, p))
                    
                    # Update min/max prices
                    if self.min_price is None or rate < self.min_price:
                        self.min_price = rate
                        self.root.after(0, lambda r=rate: self.min_price_label.config(text=f"₹ {r}"))
                    if self.max_price is None or rate > self.max_price:
                        self.max_price = rate
                        self.root.after(0, lambda r=rate: self.max_price_label.config(text=f"₹ {r}"))
                    
                    # Track consecutive same prices
                    if self.last_rate == rate:
                        self.same_price_count += 1
                    else:
                        self.same_price_count = 0
                        self.last_rate = rate
                    
                    # Only log when price changes
                    should_log = (self.last_logged_rate is None or self.last_logged_rate != rate)
                    
                    # Log price change using helper method
                    self.log_price_change(rate, should_log)
                    
                    # Check stop event during sleep (3 seconds between reads)
                    for _ in range(3):
                        if self.stop_event.is_set():
                            break
                        time.sleep(1)
                        
                except Exception as e:
                    self.error_count += 1
                    self.root.after(0, lambda err=str(e): self.log(f"Error: {err}"))
                    
                    if self.auto_restart and self.error_count >= 3:
                        self.root.after(0, lambda: self.log("Too many errors, restarting browser..."))
                        try:
                            if self.driver:
                                self.driver.quit()
                        except:
                            pass
                        
                        # Restart browser
                        try:
                            self.driver = webdriver.Chrome(options=options, service=service)
                            wait = WebDriverWait(self.driver, 15)
                            self.driver.get("https://www.safegold.com/")
                            try:
                                wait.until(EC.presence_of_element_located((By.XPATH, "/html/body/main/div/section[1]/div[2]/div/div")))
                            except Exception:
                                self.root.after(0, lambda: self.log("Restart page structure changed. Fallback fetch remains enabled."))
                            self.last_refresh_time = time.time()
                            self.error_count = 0
                            self.root.after(0, lambda: self.log("Browser restarted successfully."))
                        except Exception as restart_err:
                            self.root.after(0, lambda err=str(restart_err): self.log(f"Restart failed: {err}"))
                    
                    time.sleep(5)
                    
        except Exception as e:
            self.root.after(0, lambda err=str(e): self.log(f"Fatal error: {err}"))
        finally:
            with self.driver_lock:
                if self.driver and not self.stop_event.is_set():
                    try:
                        self.driver.quit()
                    except:
                        pass
                    self.driver = None
            self.is_running = False


# ==================== ALERTS MANAGER DIALOG ====================

class AlertsManagerDialog:
    """Dialog window for managing custom price alerts"""
    
    def __init__(self, parent, app):
        self.app = app
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("🔔 Price Alerts Manager")
        self.dialog.geometry("600x550")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # Apply theme
        theme = app.current_theme
        self.dialog.configure(bg=theme['bg'])
        
        # Title
        title_label = tk.Label(self.dialog, text="Custom Price Alerts", 
                              font=("Consolas", 14, "bold"),
                              bg=theme['bg'], fg=theme['fg'])
        title_label.pack(pady=10)
        
        # Instructions
        info_label = tk.Label(self.dialog, 
                             text="Set alerts for specific price levels. You'll be notified when price reaches your target.",
                             font=("Consolas", 9),
                             bg=theme['bg'], fg=theme['fg'], wraplength=500)
        info_label.pack(pady=5)
        
        # Add new alert frame
        add_frame = tk.LabelFrame(self.dialog, text="Add New Alert", font=("Consolas", 10, "bold"),
                                  bg=theme['bg'], fg=theme['fg'])
        add_frame.pack(fill=tk.X, padx=10, pady=10)
        
        # Price input row
        price_row = tk.Frame(add_frame, bg=theme['bg'])
        price_row.pack(fill=tk.X, padx=5, pady=5)
        
        tk.Label(price_row, text="Price (₹):", font=("Consolas", 10),
                bg=theme['bg'], fg=theme['fg']).pack(side=tk.LEFT, padx=5)
        self.price_entry = tk.Entry(price_row, width=12, font=("Consolas", 10))
        self.price_entry.pack(side=tk.LEFT, padx=5)
        
        tk.Label(price_row, text="Condition:", font=("Consolas", 10),
                bg=theme['bg'], fg=theme['fg']).pack(side=tk.LEFT, padx=10)
        self.condition_var = tk.StringVar(value="below")
        conditions = [("≤ Below/Equal", "below"), ("≥ Above/Equal", "above"), ("= Equals", "equals")]
        for text, val in conditions:
            tk.Radiobutton(price_row, text=text, variable=self.condition_var, value=val,
                          font=("Consolas", 9), bg=theme['bg'], fg=theme['fg'],
                          selectcolor=theme['btn_bg']).pack(side=tk.LEFT)
        
        # Message input row
        msg_row = tk.Frame(add_frame, bg=theme['bg'])
        msg_row.pack(fill=tk.X, padx=5, pady=5)
        
        tk.Label(msg_row, text="Message:", font=("Consolas", 10),
                bg=theme['bg'], fg=theme['fg']).pack(side=tk.LEFT, padx=5)
        self.message_entry = tk.Entry(msg_row, width=45, font=("Consolas", 10))
        self.message_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        self.message_entry.insert(0, "Gold price reached target!")
        
        # Timing settings row
        timing_row = tk.Frame(add_frame, bg=theme['bg'])
        timing_row.pack(fill=tk.X, padx=5, pady=5)
        
        tk.Label(timing_row, text="Repeat every:", font=("Consolas", 10),
                bg=theme['bg'], fg=theme['fg']).pack(side=tk.LEFT, padx=5)
        self.interval_entry = tk.Entry(timing_row, width=5, font=("Consolas", 10))
        self.interval_entry.pack(side=tk.LEFT, padx=2)
        self.interval_entry.insert(0, "30")
        tk.Label(timing_row, text="sec", font=("Consolas", 9),
                bg=theme['bg'], fg=theme['fg']).pack(side=tk.LEFT, padx=2)
        
        tk.Label(timing_row, text="Sound duration:", font=("Consolas", 10),
                bg=theme['bg'], fg=theme['fg']).pack(side=tk.LEFT, padx=(15, 5))
        self.sound_duration_entry = tk.Entry(timing_row, width=5, font=("Consolas", 10))
        self.sound_duration_entry.pack(side=tk.LEFT, padx=2)
        self.sound_duration_entry.insert(0, "5")
        tk.Label(timing_row, text="sec", font=("Consolas", 9),
                bg=theme['bg'], fg=theme['fg']).pack(side=tk.LEFT, padx=2)
        
        # Add button
        add_btn = tk.Button(add_frame, text="➕ Add Alert", command=self.add_alert,
                           font=("Consolas", 10, "bold"), bg="#4CAF50", fg="white", width=15)
        add_btn.pack(pady=10)
        
        # Current alerts frame
        alerts_frame = tk.LabelFrame(self.dialog, text="Your Alerts", font=("Consolas", 10, "bold"),
                                     bg=theme['bg'], fg=theme['fg'])
        alerts_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Alerts listbox with scrollbar
        list_frame = tk.Frame(alerts_frame, bg=theme['bg'])
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.alerts_listbox = tk.Listbox(list_frame, font=("Consolas", 10), height=10,
                                         yscrollcommand=scrollbar.set,
                                         bg=theme['text_bg'], fg=theme['text_fg'],
                                         selectbackground="#4a6da7")
        self.alerts_listbox.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.alerts_listbox.yview)
        
        # Alert management buttons
        btn_frame = tk.Frame(alerts_frame, bg=theme['bg'])
        btn_frame.pack(fill=tk.X, padx=5, pady=5)
        
        tk.Button(btn_frame, text="🗑️ Delete Selected", command=self.delete_alert,
                 font=("Consolas", 9), bg="#f44336", fg="white").pack(side=tk.LEFT, padx=5)
        
        tk.Button(btn_frame, text="✅ Toggle Enable", command=self.toggle_alert,
                 font=("Consolas", 9)).pack(side=tk.LEFT, padx=5)
        
        tk.Button(btn_frame, text="🔄 Reset All Triggers", command=self.reset_triggers,
                 font=("Consolas", 9)).pack(side=tk.LEFT, padx=5)
        
        # Status label
        self.status_label = tk.Label(self.dialog, text="", font=("Consolas", 9),
                                    bg=theme['bg'], fg="#4CAF50")
        self.status_label.pack(pady=5)
        
        # Close button
        tk.Button(self.dialog, text="Close", command=self.dialog.destroy,
                 font=("Consolas", 10), width=10).pack(pady=10)
        
        # Load existing alerts
        self.refresh_alerts_list()
    
    def add_alert(self):
        """Add a new alert from the form"""
        try:
            price = float(self.price_entry.get().strip())
            if price <= 0:
                raise ValueError("Price must be positive")
        except ValueError as e:
            self.status_label.config(text=f"❌ Invalid price: {e}", fg="#f44336")
            return
        
        # Parse interval (default 30 seconds)
        try:
            interval_seconds = int(self.interval_entry.get().strip())
            if interval_seconds < 5:
                interval_seconds = 5  # Minimum 5 seconds to prevent spam
        except ValueError:
            interval_seconds = 30
        
        # Parse sound duration (default 5 seconds)
        try:
            sound_duration = int(self.sound_duration_entry.get().strip())
            if sound_duration < 1:
                sound_duration = 1
            elif sound_duration > 30:
                sound_duration = 30  # Maximum 30 seconds
        except ValueError:
            sound_duration = 5
        
        condition = self.condition_var.get()
        message = self.message_entry.get().strip()
        if not message:
            message = f"Gold price {'fell to' if condition == 'below' else 'rose to' if condition == 'above' else 'reached'} ₹{price}"
        
        self.app.add_custom_alert(price, condition, message, 
                                   interval_seconds=interval_seconds, 
                                   sound_duration=sound_duration)
        
        # Clear form but keep timing defaults
        self.price_entry.delete(0, tk.END)
        self.message_entry.delete(0, tk.END)
        self.message_entry.insert(0, "Gold price reached target!")
        
        self.status_label.config(text=f"✅ Alert added for ₹{price} (every {interval_seconds}s, {sound_duration}s sound)", fg="#4CAF50")
        self.refresh_alerts_list()
    
    def delete_alert(self):
        """Delete the selected alert"""
        selection = self.alerts_listbox.curselection()
        if not selection:
            self.status_label.config(text="❌ Select an alert to delete", fg="#f44336")
            return
        
        index = selection[0]
        self.app.remove_custom_alert(index)
        self.status_label.config(text="✅ Alert deleted", fg="#4CAF50")
        self.refresh_alerts_list()
    
    def toggle_alert(self):
        """Toggle enable/disable for selected alert"""
        selection = self.alerts_listbox.curselection()
        if not selection:
            self.status_label.config(text="❌ Select an alert to toggle", fg="#f44336")
            return
        
        index = selection[0]
        self.app.custom_alerts[index]['enabled'] = not self.app.custom_alerts[index]['enabled']
        self.app.save_custom_alerts()
        
        status = "enabled" if self.app.custom_alerts[index]['enabled'] else "disabled"
        self.status_label.config(text=f"✅ Alert {status}", fg="#4CAF50")
        self.refresh_alerts_list()
    
    def reset_triggers(self):
        """Reset all triggered alerts"""
        self.app.reset_alert_triggers()
        self.status_label.config(text="✅ All triggers reset - alerts will fire again", fg="#4CAF50")
        self.refresh_alerts_list()
    
    def refresh_alerts_list(self):
        """Refresh the alerts listbox"""
        self.alerts_listbox.delete(0, tk.END)
        
        condition_symbols = {'below': '≤', 'above': '≥', 'equals': '='}
        
        for i, alert in enumerate(self.app.custom_alerts):
            symbol = condition_symbols.get(alert['condition'], '?')
            status_icon = "✅" if alert['enabled'] else "❌"
            interval = alert.get('interval_seconds', 30)
            sound_dur = alert.get('sound_duration', 5)
            
            # Show active/triggered status
            if alert.get('triggered', False):
                triggered_icon = "🔔 ACTIVE"
            else:
                triggered_icon = "⏳ Wait"
            
            text = f"{status_icon} {triggered_icon} | ₹{alert['price']:.0f} {symbol} | {interval}s/{sound_dur}s | {alert['message'][:20]}"
            self.alerts_listbox.insert(tk.END, text)
            
            # Color based on status
            if alert.get('triggered', False):
                self.alerts_listbox.itemconfig(i, fg="#00ff00")  # Green for active/alerting
            elif not alert['enabled']:
                self.alerts_listbox.itemconfig(i, fg="#666666")  # Darker for disabled


# ==================== END ALERTS MANAGER ====================


def main():
    root = tk.Tk()
    app = GoldBotUI(root)
    
    def on_closing():
        if app.driver:
            app.stop_event.set()
            try:
                app.driver.quit()
            except:
                pass
        root.destroy()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()


if __name__ == "__main__":
    main()
