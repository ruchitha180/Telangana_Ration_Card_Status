
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, jsonify, flash
)
from database import (
    get_card_details,
    get_dashboard_stats,
    get_all_cards,
    add_card,
    get_card_by_number,
    update_card,
    delete_card,
    get_monthly_transactions,
    get_monitoring_card_numbers,
    save_shortage_verification,
    get_shortage_verifications,
    save_live_distribution_event,
    get_live_distribution_events
)
from pathlib import Path
from threading import Timer
from datetime import datetime
from functools import lru_cache
import pandas as pd
import webbrowser
import os


# ==========================================
# FLASK CONFIGURATION
# ==========================================

app = Flask(__name__)

app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "demo_secret_key_change_before_deployment"
)

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "Admin@123"

BASE_DIR = Path(__file__).resolve().parent

DATASET_PATH = (
    BASE_DIR / "dataset" / "fpshop-card-status_2018.csv"
)

MONTH_NAMES = [
    "January", "February", "March", "April",
    "May", "June", "July", "August",
    "September", "October", "November", "December"
]


def admin_required():
    return session.get("admin_logged_in", False)


# ==========================================
# LOAD DATASET ONCE TO IMPROVE PERFORMANCE
# ==========================================

@lru_cache(maxsize=1)
def load_dataset():

    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            "Dataset not found: " + str(DATASET_PATH)
        )

    df = pd.read_csv(DATASET_PATH)

    required_columns = [
        "distName",
        "shopNo",
        "month",
        "year",
        "totalRcs",
        "rcNfsaAay",
        "rcNfsaPhh"
    ]

    missing_columns = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            "Missing columns: " + ", ".join(missing_columns)
        )

    df["distName"] = (
        df["distName"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    df["shopNo"] = (
        df["shopNo"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    numeric_columns = [
        "month",
        "year",
        "totalRcs",
        "rcNfsaAay",
        "rcNfsaPhh"
    ]

    for col in numeric_columns:
        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        ).fillna(0)

    df = df[
        (df["distName"] != "")
        & (df["shopNo"] != "")
        & (df["month"].between(1, 12))
    ].copy()

    return df


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():
    return render_template("index.html")


# ==========================================
# CHECK RATION CARD STATUS
# ==========================================

@app.route("/check_status", methods=["POST"])
def check_status():

    card_number = request.form.get(
        "card_number", ""
    ).strip().upper()

    if not card_number:
        return render_template(
            "index.html",
            error="Please enter your ration card number."
        )

    card = get_card_details(card_number)

    if card is None:
        return render_template(
            "index.html",
            error="Ration card not found. Please check your card number."
        )

    return render_template(
        "status.html",
        card=card
    )


# ==========================================
# ADMIN LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if admin_required():
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":

        username = request.form.get(
            "username", ""
        ).strip()

        password = request.form.get("password", "")

        if (
            username == ADMIN_USERNAME
            and password == ADMIN_PASSWORD
        ):
            session.clear()
            session["admin_logged_in"] = True

            # Open the lightweight admin page first.
            # Analytics loads only when the admin opens it.
            return redirect(url_for("admin_dashboard"))

        return render_template(
            "login.html",
            error="Invalid username or password."
        )

    return render_template("login.html")


# ==========================================
# ADMIN LOGOUT
# ==========================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@app.route("/admin")
def admin_dashboard():

    if not admin_required():
        return redirect(url_for("login"))

    stats = get_dashboard_stats()

    total = stats.get("total_cards", 0)
    active = stats.get("active_cards", 0)
    inactive = stats.get("inactive_cards", 0)

    all_cards = get_all_cards()

    search = request.args.get(
        "search", ""
    ).strip().lower()

    district_filter = request.args.get(
        "district", ""
    ).strip()

    status_filter = request.args.get(
        "status", ""
    ).strip()

    filtered_cards = list(all_cards)

    if search:
        filtered_cards = [
            card for card in filtered_cards
            if search in str(card[0]).lower()
            or search in str(card[1]).lower()
        ]

    if district_filter:
        filtered_cards = [
            card for card in filtered_cards
            if card[2] == district_filter
        ]

    if status_filter:
        filtered_cards = [
            card for card in filtered_cards
            if card[5] == status_filter
        ]

    # IMPORTANT:
    # admin.html expects districts as a list of
    # (district_name, card_count) pairs.
    # It does not expect an integer here.

    district_counts = {}

    for card in all_cards:

        district_name = card[2]

        if district_name:
            district_counts[district_name] = (
                district_counts.get(district_name, 0) + 1
            )

    districts = sorted(
        district_counts.items(),
        key=lambda item: item[0]
    )

    district_names = [
        item[0] for item in districts
    ]

    return render_template(
        "admin.html",
        total=total,
        active=active,
        inactive=inactive,
        districts=districts,
        cards=filtered_cards,
        district_names=district_names,
        search=search,
        district_filter=district_filter,
        status_filter=status_filter
    )


# ==========================================
# ADD RATION CARD
# ==========================================

@app.route("/add_card", methods=["GET", "POST"])
def add_ration_card():

    if not admin_required():
        return redirect(url_for("login"))

    if request.method == "POST":

        card_number = request.form.get(
            "card_number", ""
        ).strip().upper()

        holder_name = request.form.get(
            "holder_name", ""
        ).strip()

        district = request.form.get(
            "district", ""
        ).strip()

        shop_number = request.form.get(
            "shop_number", ""
        ).strip().upper()

        card_type = request.form.get(
            "card_type", ""
        ).strip()

        status = request.form.get(
            "status", ""
        ).strip()

        if not all([
            card_number,
            holder_name,
            district,
            shop_number,
            card_type,
            status
        ]):
            return render_template(
                "add_card.html",
                error="Please fill in all fields."
            )

        if card_type not in ["AAY", "PHH"]:
            return render_template(
                "add_card.html",
                error="Invalid card type."
            )

        if status not in ["Active", "Inactive"]:
            return render_template(
                "add_card.html",
                error="Invalid card status."
            )

        success = add_card(
            card_number,
            holder_name,
            district,
            shop_number,
            card_type,
            status
        )

        if success:
            return render_template(
                "add_card.html",
                message="Ration card added successfully!"
            )

        return render_template(
            "add_card.html",
            error="This ration card number already exists."
        )

    return render_template("add_card.html")


# ==========================================
# EDIT RATION CARD
# ==========================================

@app.route("/edit_card/<card_number>", methods=["GET", "POST"])
def edit_ration_card(card_number):

    if not admin_required():
        return redirect(url_for("login"))

    card = get_card_by_number(card_number)

    if card is None:
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":

        holder_name = request.form.get(
            "holder_name", ""
        ).strip()

        district = request.form.get(
            "district", ""
        ).strip()

        shop_number = request.form.get(
            "shop_number", ""
        ).strip().upper()

        card_type = request.form.get(
            "card_type", ""
        ).strip()

        status = request.form.get(
            "status", ""
        ).strip()

        if not all([
            holder_name,
            district,
            shop_number,
            card_type,
            status
        ]):
            return render_template(
                "edit_card.html",
                card=card,
                error="Please fill in all fields."
            )

        if card_type not in ["AAY", "PHH"]:
            return render_template(
                "edit_card.html",
                card=card,
                error="Invalid card type."
            )

        if status not in ["Active", "Inactive"]:
            return render_template(
                "edit_card.html",
                card=card,
                error="Invalid card status."
            )

        update_card(
            card_number,
            holder_name,
            district,
            shop_number,
            card_type,
            status
        )

        flash(
            "Ration card updated successfully.",
            "success"
        )

        return redirect(url_for("admin_dashboard"))

    return render_template(
        "edit_card.html",
        card=card
    )


# ==========================================
# DELETE RATION CARD
# ==========================================

@app.route("/delete_card/<card_number>", methods=["POST"])
def delete_ration_card(card_number):

    if not admin_required():
        return redirect(url_for("login"))

    delete_card(card_number)

    flash(
        "Ration card deleted successfully.",
        "success"
    )

    return redirect(url_for("admin_dashboard"))


# ==========================================
# ANALYTICS DASHBOARD
# ==========================================

@app.route("/analytics")
def analytics_dashboard():

    if not admin_required():
        return redirect(url_for("login"))

    try:

        # Reuse the cached dataset.
        df = load_dataset()

        district_options = sorted(
            df["distName"].unique().tolist()
        )

        selected_district = request.args.get(
            "district", ""
        ).strip()

        selected_shop = request.args.get(
            "shop", ""
        ).strip()

        district_df = df

        if selected_district in district_options:

            district_df = df[
                df["distName"] == selected_district
            ]

        else:
            selected_district = ""

        shop_options = sorted(
            district_df["shopNo"].unique().tolist()
        )

        filtered_df = district_df

        if selected_shop in shop_options:

            filtered_df = district_df[
                district_df["shopNo"] == selected_shop
            ]

        else:
            selected_shop = ""

        # DISTRICT STATISTICS

        district_data = (
            filtered_df
            .groupby("distName", as_index=False)
            .agg(
                total_cards=("totalRcs", "sum"),
                aay_cards=("rcNfsaAay", "sum"),
                phh_cards=("rcNfsaPhh", "sum")
            )
            .sort_values(
                "total_cards",
                ascending=False
            )
        )

        district_labels = district_data[
            "distName"
        ].tolist()

        district_values = [
            int(value)
            for value in district_data["total_cards"]
        ]

        # MONTHLY STATISTICS

        month_data = (
            filtered_df
            .groupby("month", as_index=False)
            .agg(
                total_cards=("totalRcs", "sum"),
                aay_cards=("rcNfsaAay", "sum"),
                phh_cards=("rcNfsaPhh", "sum")
            )
            .sort_values("month")
        )

        month_labels = [
            MONTH_NAMES[int(month) - 1]
            for month in month_data["month"]
        ]

        month_values = [
            int(value)
            for value in month_data["total_cards"]
        ]

        month_aay = [
            int(value)
            for value in month_data["aay_cards"]
        ]

        month_phh = [
            int(value)
            for value in month_data["phh_cards"]
        ]

        # FPS SHOP STATISTICS

        fps_data = (
            filtered_df
            .groupby(
                ["distName", "shopNo"],
                as_index=False
            )
            .agg(
                total_cards=("totalRcs", "sum")
            )
            .sort_values(
                "total_cards",
                ascending=False
            )
            .head(10)
        )

        fps_records = []

        for _, row in fps_data.iterrows():

            fps_records.append({
                "distName": row["distName"],
                "shopNo": row["shopNo"],
                "total_cards": int(row["total_cards"])
            })

        # UNUSUAL MONTHLY CHANGES

        anomaly_records = []

        monthly_shop_data = (
            filtered_df
            .groupby(
                [
                    "distName",
                    "shopNo",
                    "year",
                    "month"
                ],
                as_index=False
            )
            .agg(
                total_cards=("totalRcs", "sum")
            )
            .sort_values(
                [
                    "distName",
                    "shopNo",
                    "year",
                    "month"
                ]
            )
        )

        for (district, shop), group in monthly_shop_data.groupby(
            ["distName", "shopNo"]
        ):

            group = group.reset_index(drop=True)

            for i in range(1, len(group)):

                previous_row = group.iloc[i - 1]
                current_row = group.iloc[i]

                previous_count = float(
                    previous_row["total_cards"]
                )

                current_count = float(
                    current_row["total_cards"]
                )

                previous_period = (
                    int(previous_row["year"]) * 12
                    + int(previous_row["month"])
                )

                current_year = int(current_row["year"])
                current_month = int(current_row["month"])

                current_period = (
                    current_year * 12 + current_month
                )

                # Only compare consecutive months.
                if current_period - previous_period != 1:
                    continue

                if previous_count < 50:
                    continue

                percentage_change = (
                    (current_count - previous_count)
                    / previous_count
                ) * 100

                if abs(percentage_change) >= 30:

                    anomaly_records.append({
                        "district": district,
                        "shop": shop,
                        "month": MONTH_NAMES[current_month - 1],
                        "year": current_year,
                        "previous": int(previous_count),
                        "current": int(current_count),
                        "change": round(percentage_change, 2),
                        "direction": (
                            "Increase"
                            if percentage_change > 0
                            else "Decrease"
                        )
                    })

        anomaly_records.sort(
            key=lambda item: abs(item["change"]),
            reverse=True
        )

        # SUMMARY STATISTICS

        total_records = len(filtered_df)

        total_districts = (
            filtered_df["distName"].nunique()
        )

        total_fps = (
            filtered_df["shopNo"].nunique()
        )

        aay_total = int(
            filtered_df["rcNfsaAay"].sum()
        )

        phh_total = int(
            filtered_df["rcNfsaPhh"].sum()
        )

        # SHORTAGE VERIFICATION RECORDS

        shortage_records = get_shortage_verifications()

        # LIVE DISTRIBUTION RECORDS

        live_events = get_live_distribution_events()

        # REGISTERED CARD NUMBERS

        all_cards = get_all_cards()

        card_options = [
            str(card[0])
            for card in all_cards
        ]

        return render_template(
            "analytics.html",
            total_records=total_records,
            total_districts=total_districts,
            total_fps=total_fps,
            district_labels=district_labels,
            district_values=district_values,
            aay_total=aay_total,
            phh_total=phh_total,
            month_labels=month_labels,
            month_values=month_values,
            month_aay=month_aay,
            month_phh=month_phh,
            fps_records=fps_records,
            district_options=district_options,
            shop_options=shop_options,
            selected_district=selected_district,
            selected_shop=selected_shop,
            anomaly_records=anomaly_records,
            shortage_records=shortage_records,
            live_events=live_events,
            card_options=card_options
        )

    except Exception as error:

        print("Analytics Error:", repr(error))

        return (
            "Unable to load analytics dashboard. "
            "Please check the VS Code terminal. "
            + str(error)
        ), 500


# ==========================================
# MONTHLY RATION MONITORING
# ==========================================

@app.route("/ration_monitor")
def ration_monitor():

    if not admin_required():
        return redirect(url_for("login"))

    cards = get_monitoring_card_numbers()

    selected_card = request.args.get(
        "card_number", ""
    ).strip().upper()

    month_value = request.args.get(
        "month", ""
    ).strip()

    selected_month = None

    if month_value.isdigit():

        month_number = int(month_value)

        if 1 <= month_number <= 12:
            selected_month = month_number

    rows = get_monthly_transactions(
        selected_card if selected_card else None,
        selected_month
    )

    transactions = []

    for row in rows:

        month_number = int(row[4])

        if not 1 <= month_number <= 12:
            continue

        expected = float(row[7] or 0)
        received = float(row[8] or 0)

        transactions.append({
            "card_number": row[0],
            "holder_name": row[1],
            "district": row[2],
            "shop_number": row[3],
            "month_name": MONTH_NAMES[month_number - 1],
            "year": row[5],
            "commodity": row[6],
            "expected": expected,
            "received": received,
            "shortage": max(expected - received, 0),
            "status": row[9],
            "reason": row[10] or "Not recorded",
            "data_type": row[11]
        })

    return render_template(
        "ration_monitor.html",
        cards=cards,
        transactions=transactions,
        selected_card=selected_card,
        selected_month=selected_month
    )


# ==========================================
# SHORTAGE VERIFICATION
# ==========================================

@app.route(
    "/shortage_verification",
    methods=["GET", "POST"]
)
def shortage_verification():

    if not admin_required():
        return redirect(url_for("login"))

    # GET request: open the analytics page.
    if request.method == "GET":

        return redirect(
            url_for("analytics_dashboard")
            + "#shortage-verification"
        )

    try:

        card_number = request.form.get(
            "card_number", ""
        ).strip().upper()

        commodity = request.form.get(
            "commodity", ""
        ).strip()

        reason = request.form.get(
            "reason", ""
        ).strip()

        evidence_reference = request.form.get(
            "evidence_reference", ""
        ).strip()

        verification_status = request.form.get(
            "verification_status",
            "Pending"
        ).strip()

        admin_remarks = request.form.get(
            "admin_remarks", ""
        ).strip()

        month = int(
            request.form.get("month", "")
        )

        year = int(
            request.form.get("year", "")
        )

        expected_qty = float(
            request.form.get("expected_qty", "")
        )

        received_qty = float(
            request.form.get("received_qty", "")
        )

        if not 1 <= month <= 12:
            raise ValueError(
                "Month must be between 1 and 12."
            )

        if not 2000 <= year <= 2100:
            raise ValueError(
                "Enter a valid year."
            )

        if expected_qty < 0 or received_qty < 0:
            raise ValueError(
                "Quantities cannot be negative."
            )

        if received_qty > expected_qty:
            raise ValueError(
                "Received quantity cannot exceed expected quantity."
            )

        if not card_number or not commodity or not reason:
            raise ValueError(
                "Please fill in all required fields."
            )

        if verification_status not in [
            "Pending",
            "Verified",
            "Rejected"
        ]:
            raise ValueError(
                "Invalid verification status."
            )

        if (
            verification_status == "Verified"
            and not evidence_reference
        ):
            raise ValueError(
                "Evidence reference is required for Verified status."
            )

        if get_card_details(card_number) is None:
            raise ValueError(
                "Ration card number was not found."
            )

        save_shortage_verification(
            card_number=card_number,
            month=month,
            year=year,
            commodity=commodity,
            expected_qty=expected_qty,
            received_qty=received_qty,
            reason=reason,
            evidence_reference=evidence_reference,
            verification_status=verification_status,
            admin_remarks=admin_remarks,
            verified_by="admin"
        )

        flash(
            "Shortage verification saved successfully.",
            "success"
        )

    except (ValueError, TypeError) as error:

        flash(str(error), "error")

    except Exception as error:

        print(
            "Shortage Verification Error:",
            repr(error)
        )

        flash(
            "Unable to save the shortage record. "
            "Check the VS Code terminal.",
            "error"
        )

    return redirect(
        url_for("analytics_dashboard")
    )


# ==========================================
# LIVE DISTRIBUTION PAGE
# ==========================================

@app.route("/live_distribution")
def live_distribution():

    if not admin_required():
        return redirect(url_for("login"))

    events = get_live_distribution_events()

    return render_template(
        "live_distibution.html",
        events=events
    )


# ==========================================
# LIVE DISTRIBUTION API
# ==========================================

@app.route(
    "/api/live_distribution",
    methods=["POST"]
)
def receive_live_distribution():

    api_token = os.environ.get(
        "RATION_LIVE_API_TOKEN"
    )

    if not api_token:

        return jsonify({
            "success": False,
            "message": "Live API token is not configured."
        }), 503

    supplied_token = request.headers.get(
        "X-API-TOKEN", ""
    )

    if supplied_token != api_token:

        return jsonify({
            "success": False,
            "message": "Unauthorized API request."
        }), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "message": "A valid JSON request body is required."
        }), 400

    required_fields = [
        "transaction_id",
        "card_number",
        "commodity",
        "quantity",
        "event_time"
    ]

    missing_fields = [
        field for field in required_fields
        if field not in data or data[field] in ("", None)
    ]

    if missing_fields:

        return jsonify({
            "success": False,
            "message": (
                "Missing fields: "
                + ", ".join(missing_fields)
            )
        }), 400

    try:

        quantity = float(data["quantity"])

        if quantity <= 0:
            raise ValueError

        event_time = str(
            data["event_time"]
        ).strip()

        datetime.fromisoformat(
            event_time.replace("Z", "+00:00")
        )

    except (ValueError, TypeError):

        return jsonify({
            "success": False,
            "message": "Invalid quantity or event_time."
        }), 400

    transaction_id = str(
        data["transaction_id"]
    ).strip()

    card_number = str(
        data["card_number"]
    ).strip().upper()

    commodity = str(
        data["commodity"]
    ).strip()

    if not transaction_id or not card_number or not commodity:

        return jsonify({
            "success": False,
            "message": "Required fields cannot be empty."
        }), 400

    saved = save_live_distribution_event(
        transaction_id=transaction_id,
        card_number=card_number,
        commodity=commodity,
        quantity=quantity,
        event_time=event_time,
        fps_shop=str(data.get("fps_shop", "")),
        district=str(data.get("district", "")),
        source="AUTHORIZED_API"
    )

    if not saved:

        return jsonify({
            "success": False,
            "message": "Transaction ID already exists."
        }), 409

    return jsonify({
        "success": True,
        "message": "Distribution event received successfully."
    }), 201


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    url = "http://127.0.0.1:5000/login"

    Timer(
        1.5,
        lambda: webbrowser.open_new_tab(url)
    ).start()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        use_reloader=False
    )
