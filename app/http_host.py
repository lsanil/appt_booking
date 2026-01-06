import datetime
from flask import Flask, request, jsonify, redirect, Response, make_response, render_template
import logging
from typing import Dict, Any

from calendly_appointment_api import CalendlyAppointmentAPI
from calendly_oauth_api import CalendlyOAuthAPI
from calendly_web_api import CalendlyWebAPI, CalendlyRegisteredEventTypeInfo

STATE_FOLDER_PATH = "/Users/lsanil/anil/meta/python/appt_booking/app/state/"

# setup http logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger("http_host")  #httplogger
file_handler = logging.FileHandler(f"/Users/lsanil/anil/meta/python/appt_booking/app/state/http_host.log")
logger.addHandler(file_handler)

def log_http_data(resp, *args, **kwargs):
    logger.debug(f"Request metadata: {resp.request.method} {resp.request.url} {resp.request.headers}")
    logger.debug(f"Request body: {resp.request.body}")
    logger.debug(f"Response metadata: {resp.status_code} {resp.headers}")
    logger.debug(f"Response body: {resp.text}")

app = Flask(__name__)
oauth_api: CalendlyOAuthAPI = CalendlyOAuthAPI(STATE_FOLDER_PATH)
appointment_api: CalendlyAppointmentAPI = CalendlyAppointmentAPI(oauth_api)
web_api : CalendlyWebAPI = CalendlyWebAPI(STATE_FOLDER_PATH, oauth_api, appointment_api)

@app.route("/", methods=["GET"])
def home():
    return render_template("home.html")

@app.route("/admin", methods=["GET"])
def admin():
    return render_template("admin.html")

@app.route("/hybrid-api-booking", methods=["GET"])
def hybrid_api_booking():
    return render_template("hybrid_booking.html")

@app.route("/full-api-booking", methods=["GET"])
def full_api_booking():
    with open("ui/full_booking.html", "r") as html_file:
        html = html_file.read()
        #print(html)
    return html

@app.route("/calendly/admin/oauth-status", methods=["GET"])
def calendly_status():
    oauth_uri = oauth_api.get_authorize_uri()
    if oauth_api.is_authorized():
        return jsonify({"status": "Configured", "oauth_uri": oauth_uri}), 200
    else:
        return jsonify({"status": "Not Configured", "oauth_uri": oauth_uri}), 200

@app.route("/calendly/admin/oauth/code", methods=["GET"])
def calendly_cb_with_auth_code():
    oauth_code = request.args.get("code", type=str)
    if not oauth_code.strip():
        return jsonify({"error": "No oauth code found"}), 400
    print(f"Oauth code: {oauth_code}")
    oauth_api.fetch_access_token_from_code(oauth_code)
    return redirect("/admin", code=302)  #temporay redirect

@app.route("/calendly/admin/oauth-config", methods=["GET"])
def calendly_oauth_config():
    creds_and_token_data: Dict[str, Any] = oauth_api.get_creds_and_token_data()
    resp = make_response(jsonify(creds_and_token_data), 200)
    resp.headers["Content-Language"] = "en"
    resp.headers["Content-Type"] = "application/json"
    return resp

@app.route("/calendly/admin/clear-oauth-config", methods=["GET"])
def calendly_oauth_clear_config():
    oauth_api.clear_token_data()
    return redirect("/admin", code=302)

@app.route("/calendly/admin/event-types", methods=["GET"])
def fetch_event_types() -> Response:
    event_types = web_api.fetch_event_types()
    resp = make_json_response(event_types, 200)
    return resp

@app.route("/calendly/admin/registered-event-type", methods=["GET"])
def fetch_registered_event_type_info()-> Response:
    reg_event_type = web_api.get_registered_event_type_info()
    if reg_event_type is None:
        return make_json_response({"error": "No registered event type found, register event first", "error_code": "EventTypeNotRegistered"}, 400)
    resp = make_response(CalendlyRegisteredEventTypeInfo.to_json(reg_event_type), 200)
    resp.headers["Content-Language"] = "en"
    resp.headers["Content-Type"] = "application/json"
    return resp

@app.route("/calendly/admin/register-event-type", methods=["POST"])
def register_event_type() -> Response:
    if not request.is_json:
        return make_json_response({"error": "Request must be JSON"}, 400)
    data = request.get_json(silent=True)
    if data is None:
        return make_json_response({"error": "Invalid JSON format"}, 400)
    web_api.register_event_type_for_scheduling(data["event_type_uri"], data["location_kind"], data["location_value"])
    resp = make_json_response({"success": True}, 200)
    return resp

@app.route("/calendly/booking/availability", methods=["GET"])
def fetch_event_availability() -> Response:
    start_time_str = request.args.get("start_time", type=str)
    end_time_str = request.args.get("end_time", type=str)
    if start_time_str.strip() == "" or end_time_str.strip() == "":
        return make_json_response({"error": "start_time and end_time are required"}, 400)
    start_time = datetime.datetime.fromisoformat(start_time_str)
    end_time = datetime.datetime.fromisoformat(end_time_str)
    reg_event_type = web_api.get_registered_event_type_info()

    s = appointment_api.fetch_event_type_availability_slots(reg_event_type.event_type_uri, reg_event_type.event_duration_in_mins , start_time, end_time)
    resp = make_json_response(s, 200)
    return resp

def make_json_response(data: Any, status_code: int = 200) -> Response:
    resp = make_response(jsonify(data), status_code)
    resp.headers["Content-Language"] = "en"
    resp.headers["Content-Type"] = "application/json"
    return resp

'''
@app.after_request
def log_response(resp):
    log_http_data(resp)
'''

# start the web server
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8443, debug=True)
