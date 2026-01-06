/**
 * Calendly Hybrid Booking - JavaScript Module
 * Handles availability fetching and appointment booking functionality
 */

// ===== Configuration =====
const CONFIG = {
    numSlotsPerRow: 5,
    bufferHours: 3,              // Minimum hours from now before the first available slot
    availabilityWindowDays: 4,   // Number of days to fetch availability for
    apiEndpoint: "/calendly/booking/availability",
    debug: true                 // Set to true to enable console logging
};

// ===== Initialization =====
window.onload = function () {
    const confirmationTable = document.getElementById("confirmationTable");
    confirmationTable.hidden = true;
    const confirmSlotButton = document.getElementById("confirmSlotButton");
    confirmSlotButton.disabled = true;
    confirmSlotButton.onclick = (event) => handleClickConfirmSlot(event);
    const getAvailabilityButton = document.getElementById("getAvailabilityButton");
    getAvailabilityButton.onclick = (event) => handleClickGetAvailability(event);
};

// ===== Utility Functions =====
function getISOWithTimezone(date) {
    const timezoneOffsetMinutes = date.getTimezoneOffset();
    const offsetHours = Math.floor(Math.abs(timezoneOffsetMinutes) / 60);
    const offsetMins = Math.abs(timezoneOffsetMinutes) % 60;
    const sign = timezoneOffsetMinutes <= 0 ? '+' : '-';

    const pad = (n) => String(n).padStart(2, '0');

    const year = date.getFullYear();
    const month = pad(date.getMonth() + 1);
    const day = pad(date.getDate());
    const hours = pad(date.getHours());
    const minutes = pad(date.getMinutes());
    const seconds = pad(date.getSeconds());

    return `${year}-${month}-${day}T${hours}:${minutes}:${seconds}${sign}${pad(offsetHours)}:${pad(offsetMins)}`;
}

function addEmptyRow(table) {
    const emptyRow = document.createElement("tr");
    const emptyCol = document.createElement("td");
    emptyCol.colSpan = CONFIG.numSlotsPerRow;
    emptyCol.textContent = "  ";
    emptyRow.appendChild(emptyCol);
    table.appendChild(emptyRow);
}

function debugLog(...args) {
    if (CONFIG.debug) {
        console.log(...args);
    }
}

// ===== API Functions =====
function handleClickGetAvailability(event) {
    const button = event.target;
    button.disabled = true;

    const promise = fetchAvailabilityFromServer();
    promise.then(serverAvailability => {
        if (serverAvailability === null) {
            debugLog("No availability found.");
            return;
        }
        const uiAvailabilityInfo = formatServerAvailabilityForDisplay(serverAvailability);
        handleClickGetAvailabilityAfterDataLoad(uiAvailabilityInfo);
    }).catch(error => {
        console.error("Error fetching availability:", error);
        throw error;
    }).finally(() => {
        button.disabled = false;
    });
}

async function fetchAvailabilityFromServer() {
    const getBufferedStartTime = (date) => {
        const result = new Date(date);
        result.setHours(date.getHours() + CONFIG.bufferHours);
        result.setMinutes(0, 0, 0);
        return result;
    };

    const getEndDate = (startDate) => {
        const ed = new Date(startDate);
        ed.setDate(startDate.getDate() + CONFIG.availabilityWindowDays);
        return ed;
    };

    const startDate = getBufferedStartTime(new Date());
    const endDate = getEndDate(startDate);

    const url = new URL(CONFIG.apiEndpoint, window.location.origin);
    const params = {start_time: getISOWithTimezone(startDate), end_time: getISOWithTimezone(endDate)};
    url.search = new URLSearchParams(params).toString();
    const request = new Request(url, {method: 'GET'});

    const response = await fetch(request);
    if (!response.ok) {
        throw new Error(`HTTP error, GET: ${url.toString()} status: ${response.status}`);
    }
    return await response.json();
}

// ===== Data Formatting Functions =====
function formatServerAvailabilityForDisplay(serverAvailability) {
    const dateFormatter = new Intl.DateTimeFormat('en-US', {year: 'numeric', month: '2-digit', day: '2-digit'});
    const timeFormatter = new Intl.DateTimeFormat('en-US', {hour: '2-digit', hour12: true, minute: '2-digit'});

    if (serverAvailability.slots === undefined || serverAvailability.slots === null || serverAvailability.slots.length === 0) {
        return null;
    }

    const uiAvailabilityInfo = {
        availability: []
    };

    serverAvailability.slots.forEach(s => {
        const startDateTime = new Date(s.start_time);

        // Format the time from YYYY-MM-DDTHH:MM:SSZ to HH:MM AM/PM
        const startTimeStr = timeFormatter.format(startDateTime);

        // Format the date from MM/DD/YYYY to YYYY-MM-DD
        let startDateStr = dateFormatter.format(startDateTime);
        let startDateStrParts = startDateStr.split("/");
        startDateStr = startDateStrParts[2] + "-" + startDateStrParts[0] + "-" + startDateStrParts[1];

        const daySlotItem = {};
        daySlotItem.start_time = startTimeStr;
        daySlotItem.raw_slot = s;

        let daySlot = findDaySlot(uiAvailabilityInfo, startDateStr);
        if (daySlot === null) {
            uiAvailabilityInfo.availability.push({date: startDateStr, slots: [daySlotItem]});
        } else {
            daySlot.slots.push(daySlotItem);
        }
    });

    debugLog(JSON.stringify(uiAvailabilityInfo));
    return uiAvailabilityInfo;
}

function findDaySlot(availabilityInfo, dateString) {
    if (availabilityInfo === null || availabilityInfo.availability === null || availabilityInfo.availability.length === 0) {
        return null;
    }

    return availabilityInfo.availability.find(a => a.date === dateString) || null;
}

// ===== Date Label Functions =====
function getDateLabel(dateString) {
    // Parse the input date (assumes format "YYYY-MM-DD")
    const inputDate = new Date(dateString + "T00:00:00");
    const today = new Date();
    const dayNames = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

    // Reset time to midnight for comparison
    today.setHours(0, 0, 0, 0);

    // Calculate the difference in days
    const diffTime = inputDate.getTime() - today.getTime();
    const diffDays = Math.round(diffTime / (1000 * 60 * 60 * 24));

    if (diffDays === 0) {
        return `${dateString} (Today)`;
    } else if (diffDays === 1) {
        return `${dateString} (Tomorrow)`;
    } else if (diffDays > 1 && diffDays <= 6) {
        // Return day name for dates within the next week
        return `${dateString} (${dayNames[inputDate.getDay()]})`;
    } else if (diffDays >= 7 && diffDays <= 14) {
        return `${dateString} (Next Week's ${dayNames[inputDate.getDay()]})`;
    } else {
        // For dates beyond a week, return the original date
        return dateString;
    }
}

// ===== UI Rendering Functions =====
function handleClickGetAvailabilityAfterDataLoad(availabilityInfo) {
    const availabilityTable = document.getElementById("availabilityTable");
    availabilityTable.innerHTML = "";
    const confirmationTable = document.getElementById("confirmationTable");
    confirmationTable.hidden = true;
    const confirmSlotButton = document.getElementById("confirmSlotButton");
    confirmSlotButton.disabled = true;

    if (availabilityInfo === null) {
        return;
    }

    const availabilityRecords = availabilityInfo.availability;
    if (availabilityRecords.length === 0) {
        return;
    }

    // Make confirmation option visible
    confirmationTable.hidden = false;

    // Insert a header row for the appointment message
    const headerRow = document.createElement("tr");
    const headerCol = document.createElement("td");
    headerCol.textContent = "When would you like to tour the property?";
    headerCol.style.fontWeight = "bold";
    headerCol.colSpan = CONFIG.numSlotsPerRow;
    headerRow.appendChild(headerCol);
    availabilityTable.appendChild(headerRow);
    addEmptyRow(availabilityTable);

    availabilityRecords.forEach(function (record) {
        // Date row
        const dateRow = document.createElement("tr");
        const dateCol = document.createElement("td");
        dateCol.textContent = getDateLabel(record.date);
        dateCol.style.fontWeight = "bold";
        dateCol.colSpan = CONFIG.numSlotsPerRow;
        dateRow.appendChild(dateCol);
        availabilityTable.appendChild(dateRow);

        // Slots row
        let slotsRow = null;
        for (let i = 0; i < record.slots.length; i++) {
            if (i % CONFIG.numSlotsPerRow === 0) {
                slotsRow = document.createElement("tr");
                availabilityTable.appendChild(slotsRow);
            }

            const slotCol = document.createElement("td");
            const slotButton = document.createElement("button");
            slotButton.className = "slotButton";
            slotButton.textContent = record.slots[i].start_time;
            slotButton.onclick = (event) => handleClickSelectSlot(event);
            slotButton.dataset.rawSlot = JSON.stringify(record.slots[i].raw_slot);
            slotCol.appendChild(slotButton);
            slotsRow.appendChild(slotCol);
        }

        // Add empty row
        addEmptyRow(availabilityTable);
    });
}

// ===== Event Handlers =====
function handleClickSelectSlot(event) {
    const selectedTimeText = document.getElementById("selectedTimeText");
    selectedTimeText.value = event.target.textContent;
    const confirmSlotButton = document.getElementById("confirmSlotButton");
    confirmSlotButton.dataset.rawSlot = event.target.dataset.rawSlot;
    confirmSlotButton.disabled = false;
    confirmSlotButton.focus();
}

function handleClickConfirmSlot(event) {
    let rs = event.target.dataset.rawSlot;
    let rj = JSON.parse(rs);
    const schedulingUrl = rj["scheduling_url"];

    // Allowed params: first_name, last_name, email, a1 (phone number)
    // If location kind is in_bound call, phone number is required and specified via `location` parameter

    const firstName = document.getElementById("firstName").value;
    const lastName = document.getElementById("lastName").value;
    const email = document.getElementById("email").value;
    const phone = document.getElementById("phone").value;

    if (!firstName || !lastName || !email || !phone) {
        alert("Please fill in all required fields.");
        return;
    }

    let encodedQueryParams = "first_name=" + encodeURIComponent(firstName) +
        "&last_name=" + encodeURIComponent(lastName) +
        "&email=" + encodeURIComponent(email) +
        "&a1=" + encodeURIComponent(phone);
    let prefilledSchedulingUrl = schedulingUrl + "?" + encodedQueryParams;

    debugLog(prefilledSchedulingUrl);
    window.open(prefilledSchedulingUrl, '_blank');
}
