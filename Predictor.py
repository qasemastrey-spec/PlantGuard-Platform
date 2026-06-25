import streamlit as st
import requests
import folium
from streamlit_folium import st_folium
from geopy.geocoders import Nominatim
import pandas as pd
from datetime import datetime

# 1. إعدادات الواجهة بمستوى تجاري احترافي
st.set_page_config(page_title="PlantGuard Platform", page_icon="🛡️", layout="wide")

# تخصيص المظهر الخارجي وتثبيت الهوية الزراعية البصرية عبر CSS
st.markdown("""
    <style>
    .stApp { background-color: #f9fbf9; }
    h1, h2, h3, h4 { color: #1b5e20 !important; font-family: 'Cairo', sans-serif; font-weight: 700; }
    
    .stButton>button {
        background-color: #2e7d32 !important; color: white !important;
        font-size: 18px !important; font-weight: bold !important;
        border-radius: 30px !important; padding: 0.6rem 2.5rem !important;
        border: none !important; box-shadow: 0 4px 6px rgba(46, 125, 50, 0.2);
    }
    .stButton>button:hover { background-color: #1b5e20 !important; }
    
    .weather-card {
        background: white; padding: 15px; border-radius: 12px;
        box-shadow: 0 4px 15px rgba(0,0,0,0.04); border-top: 4px solid #81c784; text-align: center;
    }
    .main-card { padding: 25px; border-radius: 16px; margin-bottom: 20px; text-align: center; box-shadow: 0 8px 24px rgba(0,0,0,0.05); }
    .login-container { max-width: 450px; margin: 80px auto; padding: 30px; background: white; border-radius: 16px; box-shadow: 0 10px 30px rgba(0,0,0,0.08); border-bottom: 5px solid #2e7d32; }
    </style>
""", unsafe_allow_html=True)

# 2. إدارة نظام تسجيل الدخول آلياً
if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False

USER_CREDENTIALS = {"admin": "plantguard2026", "farmer": "jordan2026"}

if not st.session_state["authenticated"]:
    st.markdown('<div class="login-container">', unsafe_allow_html=True)
    st.markdown("<h2 style='text-align: center; margin-bottom: 20px;'>🔐 تسجيل الدخول لـ PlantGuard</h2>", unsafe_allow_html=True)
    username = st.text_input("اسم المستخدم:")
    password = st.text_input("كلمة المرور:", type="password")
    if st.button("دخول المنصة", use_container_width=True):
        if username in USER_CREDENTIALS and USER_CREDENTIALS[username] == password:
            st.session_state["authenticated"] = True
            st.session_state["username"] = username
            st.rerun()
        else:
            st.error("❌ اسم المستخدم أو كلمة المرور غير صحيحة.")
    st.markdown('</div>', unsafe_allow_html=True)
    st.stop()

# --- إدارة الـ Session State التراكمي للذاكرة المرضية ---
if "main_lat" not in st.session_state:
    st.session_state["main_lat"] = 32.1911   
if "main_lon" not in st.session_state:
    st.session_state["main_lon"] = 35.6133
if "zoom_level" not in st.session_state:
    st.session_state["zoom_level"] = 13
if "disease_history" not in st.session_state:
    st.session_state["disease_history"] = [
        {"تاريخ التقرير": "2026-06-20", "المنطقة / الحوض": "دير علا", "المحصول": "البندورة (Tomato)", "نوع المرض": "اللفحة المتأخرة", "حالة الشدة الميدانية": "🟡 متوسطة", "الإجراء المتخذ والرش": "تم رش مبيد نحاسي وقائي لتثبيط البقع"}
    ]
if "zone_name" not in st.session_state:
    st.session_state["zone_name"] = "وادي الأردن / دير علا"

# --- تبويبات التنقل الجانبية تحت تسجيل الخروج ---
with st.sidebar:
    st.markdown(f"👤 مرحباً بك المهندس: **{st.session_state['username']}**")
    if st.button("🚪 تسجيل الخروج", use_container_width=True):
        st.session_state["authenticated"] = False
        st.rerun()
        
    st.divider()
    st.markdown("### 🗺️ لوحة التحكم الجانبية")
    page_selection = st.radio(
        "انتقل بين أقسام المنصة:",
        ["🔍 فحص الحقل والتبليغ الحي", "📚 سجل الذاكرة المرضية"]
    )

# --- قاعدة البيانات الأكاديمية الصارمة من USPest.org ---
DISEASE_DATABASE = {
    "البندورة (Tomato)": {
        "اللفحة المتأخرة (Late Blight)": {"t_base": 7.0, "t_upper": 25.0, "rh_cut": 88, "gdd_target": 60, "rh_target": 24},
        "اللفحة المبكرة (Early Blight)": {"t_base": 10.0, "t_upper": 32.0, "rh_cut": 85, "gdd_target": 75, "rh_target": 20},
        "البياض الدقيقي (Powdery Mildew)": {"t_base": 10.0, "t_upper": 26.0, "rh_cut": 70, "gdd_target": 80, "rh_target": 15},
        "العفن الرمادي (Gray Mold)": {"t_base": 2.0, "t_upper": 23.0, "rh_cut": 92, "gdd_target": 45, "rh_target": 30}
    },
    "البطاطا (Potato)": {
        "اللفحة المتأخرة (Late Blight)": {"t_base": 7.0, "t_upper": 25.0, "rh_cut": 88, "gdd_target": 60, "rh_target": 24},
        "اللفحة المبكرة (Early Blight)": {"t_base": 10.0, "t_upper": 32.0, "rh_cut": 85, "gdd_target": 75, "rh_target": 20}
    },
    "الفلفل (Pepper)": {
        "البياض الدقيقي (Powdery Mildew)": {"t_base": 10.0, "t_upper": 26.0, "rh_cut": 70, "gdd_target": 80, "rh_target": 15},
        "العفن الرمادي (Gray Mold)": {"t_base": 2.0, "t_upper": 23.0, "rh_cut": 92, "gdd_target": 45, "rh_target": 30}
    },
    "الباذنجان (Eggplant)": {
        "البياض الدقيقي (Powdery Mildew)": {"t_base": 10.0, "t_upper": 26.0, "rh_cut": 70, "gdd_target": 80, "rh_target": 15},
        "العفن الرمادي (Gray Mold)": {"t_base": 2.0, "t_upper": 23.0, "rh_cut": 92, "gdd_target": 45, "rh_target": 30}
    },
    "الخيار (Cucumber)": {
        "البياض الزغبي (Downy Mildew)": {"t_base": 8.0, "t_upper": 24.0, "rh_cut": 90, "gdd_target": 65, "rh_target": 18},
        "البياض الدقيقي (Powdery Mildew)": {"t_base": 10.0, "t_upper": 32.0, "rh_cut": 70, "gdd_target": 80, "rh_target": 15}
    },
    "الكوسا (Zucchini)": {
        "البياض الدقيقي (Powdery Mildew)": {"t_base": 10.0, "t_upper": 26.0, "rh_cut": 70, "gdd_target": 80, "rh_target": 15},
        "البياض الزغبي (Downy Mildew)": {"t_base": 8.0, "t_upper": 24.0, "rh_cut": 90, "gdd_target": 65, "rh_target": 18}
    },
    "البطيخ (Watermelon)": {
        "البياض الدقيقي (Powdery Mildew)": {"t_base": 10.0, "t_upper": 26.0, "rh_cut": 70, "gdd_target": 80, "rh_target": 15},
        "البياض الزغبي (Downy Mildew)": {"t_base": 8.0, "t_upper": 24.0, "rh_cut": 90, "gdd_target": 65, "rh_target": 18}
    }
}

def calculate_precision_risk(hourly_data, env_type, selected_crop, selected_disease):
    temperatures = hourly_data.get("temperature_2m", [])
    humidity = hourly_data.get("relative_humidity_2m", [])
    config = DISEASE_DATABASE[selected_crop][selected_disease]
    T_BASE, T_UPPER, RH_CUTOFF, GDD_TARGET, RH_TARGET = config["t_base"], config["t_upper"], config["rh_cut"], config["gdd_target"], config["rh_target"]
    
    for i in range(len(temperatures)):
        if env_type == "بيوت بلاستيكية (Protected)":
            temperatures[i] += 3.5
            humidity[i] = min(humidity[i] + 15, 100)

    total_gdd, critical_rh_hours, kill_hours = 0.0, 0, 0
    for i in range(len(temperatures)):
        t_hour, rh_hour = temperatures[i], humidity[i]
        if t_hour > T_UPPER:
            kill_hours += 1
        elif t_hour >= T_BASE:
            total_gdd += (t_hour - T_BASE) / 24.0
        if rh_hour >= RH_CUTOFF and t_hour <= T_UPPER:
            critical_rh_hours += 1

    progress = min(int((total_gdd / GDD_TARGET) * 50 + (critical_rh_hours / RH_TARGET) * 50), 100) if critical_rh_hours > 0 else 0
    return progress, kill_hours

# --- الشاشة الأولى: فحص الحقل والتبليغ الحي ---
if page_selection == "🔍 فحص الحقل والتبليغ الحي":
    st.markdown("""
        <div style="background-color: #e8f5e9; padding: 20px; border-radius: 12px; border-left: 6px solid #2e7d32; margin-bottom: 25px;">
            <h1 style="margin: 0; font-size: 28px;">🛡️ منصة PlantGuard الرقمية لحماية حقول الأردن</h1>
            <p style="margin: 5px 0 0 0; color: #388e3c; font-size: 16px;">نظام إنذار مبكر ومراقبة مناخية ذكية عبر الأقمار الصناعية ومحاكاة الذاكرة المرضية للأحواض.</p>
        </div>
    """, unsafe_allow_html=True)

    col_left_panel, col_right_map = st.columns([1, 1.2])

    with col_left_panel:
        st.subheader("📋 مواصفات الحقل والآفة")
        family = st.selectbox("العائلة النباتية:", ["العائلة الباذنجانية (Solanaceae)", "العائلة القرعية (Cucurbitaceae)"])
        crop_options = ["البندورة (Tomato)", "البطاطا (Potato)", "الفلفل (Pepper)", "الباذنجان (Eggplant)"] if "الباذنجانية" in family else ["الخيار (Cucumber)", "الكوسا (Zucchini)", "البطيخ (Watermelon)"]
        selected_crop = st.selectbox("المحصول الزراعي الحالي:", crop_options)
        disease_options = list(DISEASE_DATABASE[selected_crop].keys())
        selected_disease = st.selectbox("المرض المراد رصده بيولوجياً:", disease_options)
        env_type = st.selectbox("🌿 بيئة ونظام الزراعة الحالي:", ["زراعة مكشوفة (Open Field)", "بيوت بلاستيكية (Protected)"])
        
        st.divider()
        st.subheader("🔍 ابحث عن اسم منطقتك")
        search_query = st.text_input("اكتب اسم بلدتك أو منطقتك (مثال: دير علا، الخالدية، غور الصافي):", "")
        
        if st.button("🔍 ابحث عن حوض المنطقة", use_container_width=True):
            if search_query:
                try:
                    geolocator = Nominatim(user_agent="plantguard_jordan_secure_v17")
                    location = geolocator.geocode(f"{search_query}, Jordan", timeout=12)
                    if location and (30.0 <= location.latitude <= 33.5) and (34.5 <= location.longitude <= 37.5):
                        st.session_state["main_lat"] = location.latitude
                        st.session_state["main_lon"] = location.longitude
                        st.session_state["zoom_level"] = 15
                        st.session_state["zone_name"] = search_query
                        st.success(f"🎯 تم العثور على الحوض الجغرافي.")
                        st.rerun()
                    else:
                        st.error("❌ العنوان غير دقيق، اكتب اسم البلدة مجرداً.")
                except Exception:
                    st.error("خطأ مؤقت في خادم الأقمار، أعد المحاولة.")

    with col_right_map:
        st.subheader("🛰️ خريطة حوض المزرعة بالأقمار الصناعية")
        m = folium.Map(
            location=[st.session_state["main_lat"], st.session_state["main_lon"]], 
            zoom_start=st.session_state["zoom_level"], 
            tiles="https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}", 
            attr="Google Satellite Hybrid"
        )
        m.add_child(folium.LatLngPopup())
        map_data = st_folium(m, height=410, use_container_width=True, key=f"sat_map_layer_{st.session_state['main_lat']}")

        clicked_lat = st.session_state["main_lat"]
        clicked_lon = st.session_state["main_lon"]
        if map_data and map_data.get("last_clicked"):
            clicked_lat = map_data["last_clicked"]["lat"]
            clicked_lon = map_data["last_clicked"]["lng"]

        st.markdown(f"<div style='background-color:#e8f5e9; padding:10px; border-radius:8px; text-align:center; color:#2e7d32; font-weight:bold;'>🎯 حوض الفحص النشط: {st.session_state['zone_name']} ({clicked_lat:.4f}, {clicked_lon:.4f})</div>", unsafe_allow_html=True)

    st.divider()
    
    # --- إصلاح الزر: تشغيل محرك الطقس والتقرير الفني الكامل والمقاييس الستة الملونة هنا ---
    if st.button("📊 إصدار التقرير الفني المباشر وتحليل الطقس", use_container_width=True):
        with st.spinner("جاري سحب بيانات الأرصاد وتحليل المنحنيات البيولوجية للحقل..."):
            url = f"https://api.open-meteo.com/v1/forecast?latitude={clicked_lat}&longitude={clicked_lon}&hourly=temperature_2m,relative_humidity_2m&current=temperature_2m,apparent_temperature,relative_humidity_2m,rain,wind_speed_10m,uv_index&forecast_days=5"
            try:
                response = requests.get(url)
                if response.status_code == 200:
                    data_json = response.json()
                    hourly_data = data_json["hourly"]
                    current_data = data_json.get("current", {})
                    
                    c_temp = current_data.get("temperature_2m", 0.0)
                    c_apparent = current_data.get("apparent_temperature", 0.0)
                    c_rh = current_data.get("relative_humidity_2m", 0)
                    c_rain = current_data.get("rain", 0.0)
                    c_wind = current_data.get("wind_speed_10m", 0.0)
                    c_uv = current_data.get("uv_index", 0.0)
                    
                    # عرض المقاييس الستة المتفق عليها
                    st.subheader("📈 لوحة الرصد المناخي الفوري في مزرعتك")
                    w1, w2, w3, w4, w5, w6 = st.columns(6)
                    w1.markdown(f'<div class="weather-card"><b>🌡️ الحرارة المحسوسة</b><br><span style="font-size:18px; color:#2e7d32; font-weight:bold;">{c_apparent:.1f} °C</span></div>', unsafe_allow_html=True)
                    w2.markdown(f'<div class="weather-card"><b>📉 الحرارة بالظل</b><br><span style="font-size:18px; color:#2e7d32; font-weight:bold;">{c_temp:.1f} °C</span></div>', unsafe_allow_html=True)
                    w3.markdown(f'<div class="weather-card"><b>💧 الرطوبة الجوية</b><br><span style="font-size:18px; color:#2e7d32; font-weight:bold;">{c_rh} %</span></div>', unsafe_allow_html=True)
                    w4.markdown(f'<div class="weather-card"><b>🍃 سرعة الرياح</b><br><span style="font-size:18px; color:#2e7d32; font-weight:bold;">{c_wind:.1f} km/h</span></div>', unsafe_allow_html=True)
                    w5.markdown(f'<div class="weather-card"><b>☀️ مؤشر الأشعة UV</b><br><span style="font-size:18px; color:#2e7d32; font-weight:bold;">{c_uv:.1f}</span></div>', unsafe_allow_html=True)
                    w6.markdown(f'<div class="weather-card"><b>🌧️ الهطول الحالي</b><br><span style="font-size:18px; color:#2e7d32; font-weight:bold;">{c_rain:.1f} mm</span></div>', unsafe_allow_html=True)
                    
                    # حساب درجة الخطورة الوبائية للفطر
                    risk_score, kill_hours = calculate_precision_risk(hourly_data, env_type, selected_crop, selected_disease)
                    
                    st.write("<br>", unsafe_allow_html=True)
                    st.subheader("📊 التقرير الإرشادي النهائي لمتخذ القرار")
                    
                    if kill_hours >= 20 or risk_score <= 25:
                        st.markdown(f'<div class="main-card" style="background-color: #e8f5e9; border: 2px solid #a5d6a7; color: #1b5e20;"><h2>🟢 آمن ومستقر (لا ترش)</h2><p style="font-size: 17px;">الجو يعمل كمعقم طبيعي يمنع أبواغ فطر <b>{selected_disease}</b> من النمو.</p><h4>📋 التوصية الفنية: وفر تكاليفك، الحقل في أمان كامل!</h4></div>', unsafe_allow_html=True)
                    elif 25 < risk_score < 65:
                        st.markdown(f'<div class="main-card" style="background-color: #fffde7; border: 2px solid #fff59d; color: #f57f17;"><h2>🟡 انتبه ومراقبة (جهز المرشة)</h2><p style="font-size: 17px;">تحرك بيولوجي طفيف للفطر بالأفق نتيجة اعتدال الأجواء.</p><h4>📋 التوصية الفنية: راقب الحقل دورياً دون رش حالياً.</h4></div>', unsafe_allow_html=True)
                    else:
                        wind_warning = f"<br><b style='color:#b71c1c;'>🚨 تنبيه: سرعة الرياح ({c_wind:.1f} km/h) عالية وتمنع الرش الفوري!</b>" if c_wind > 15 else ""
                        st.markdown(f'<div class="main-card" style="background-color: #ffebee; border: 2px solid #ef9a9a; color: #c62828;"><h2>🔴 خطر حرج (رش فوراً)</h2><p style="font-size: 17px;">تطابق شروط التفشي الوبائي لفطر <b>{selected_disease}</b> في الحقل.{wind_warning}</p><h4>📋 التوصية الفنية: جدوِل رش وقائي جهازي فوراً لحماية المحصول!</h4></div>', unsafe_allow_html=True)
                    
                    st.progress(risk_score / 100.0)
                else:
                    st.error("فشل في الاتصال بسيرفر الأرصاد.")
            except Exception as e:
                st.error(f"خطأ في معالجة البيانات الجوية: {e}")

    st.divider()
    st.subheader("✍️ دفتر التقرير الذاتي للمزارع (تحديث الذاكرة المرضية للحقل)")
    col_report1, col_report2 = st.columns(2)
    with col_report1:
        user_report_disease = st.selectbox("ما هو المرض الفعلي الذي ظهر في حقلك اليوم؟", ["لا يوجد / سليم", "البياض الدقيقي (Powdery Mildew)", "اللفحة المتأخرة (Late Blight)", "اللفحة المبكرة (Early Blight)", "العفن الرمادي (Gray Mold)", "البياض الزغبي (Downy Mildew)"])
        user_severity = st.selectbox("ما هي شدة وبائية الإصابة المرصودة بالعين المجردة؟", ["🟢 خفيفة (بقع أولية)", "🟡 متوسطة (انتشار جزئي بالحوض)", "🔴 شديدة (تدمير كامل للأوراق)"])
    with col_report2:
        user_action = st.text_input("ما هو الإجراء أو نوع المبيد الزراعي الذي رشيته اليوم؟:", "")

    if st.button("📝 توثيق وربط هذا التقرير في الذاكرة المرضية للمزرعة", use_container_width=True):
        if user_report_disease == "لا يوجد / سليم":
            st.warning("⚠️ يرجى تحديد نوع المرض المرصود أولاً لتوثيقه بالسجل.")
        else:
            new_log = {
                "تاريخ التقرير": datetime.now().strftime("%Y-%m-%d"),
                "المنطقة / الحوض": st.session_state["zone_name"],
                "المحصول": selected_crop,
                "نوع المرض": user_report_disease,
                "حالة الشدة الميدانية": user_severity,
                "الإجراء المتخذ والرش": user_action if user_action else "لم يتم الرش بعد / مراقبة"
            }
            st.session_state["disease_history"].insert(0, new_log)
            st.success("✅ تم حفظ التقرير بنجاح ونقله إلى سجل الذاكرة المرضية!")
            st.rerun()

# --- الشاشة الثانية: سجل الذاكرة المرضية المنفصلة بالكامل ---
elif page_selection == "📚 سجل الذاكرة المرضية":
    st.markdown("""
        <div style="background-color: #e8f5e9; padding: 20px; border-radius: 12px; border-left: 6px solid #2e7d32; margin-bottom: 25px;">
            <h1 style="margin: 0; font-size: 28px;">📚 الذاكرة المرضية التاريخية الموثقة للحقول (Disease History Log)</h1>
            <p style="margin: 5px 0 0 0; color: #388e3c; font-size: 16px;">ملف التاريخ الطبي التراكمي للمحاصيل لمتابعة سلوك الأوبئة والإجراءات الكيماوية والزراعية المطبقة.</p>
        </div>
    """, unsafe_allow_html=True)
    
    if st.session_state["disease_history"]:
        df_history = pd.DataFrame(st.session_state["disease_history"])
        st.dataframe(df_history, use_container_width=True, hide_index=True)
    else:
        st.info("ℹ️ السجل فارغ حالياً.")