$(document).ready(function(){
    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }

    let activeSaveBtn = null;
    $(document).on("click", ".open-save-modal", function() {
        if (!window.IS_AUTHENTICATED) {
            window.location.href = "/login/";
            return;
        }
        activeSaveBtn = $(this);
        $("#modalEventId").val(activeSaveBtn.data("id"));
        $("#modalEventName").val(activeSaveBtn.data("name"));
        $("#modalVenueName").val(activeSaveBtn.data("venue"));
        $("#modalVenueLocation").val(activeSaveBtn.data("location"));
        $("#modalEventDate").val(activeSaveBtn.data("date"));
        $("#modalEventTime").val(activeSaveBtn.data("time"));
        $("#modalImageUrl").val(activeSaveBtn.data("image"));
        $("#modalTicketUrl").val(activeSaveBtn.data("url"));
        $("#modalEventTitleDisplay").text(activeSaveBtn.data("name"));

        const modal = new bootstrap.Modal(document.getElementById('saveEventModal'));
        modal.show();
    });

    $("#confirmSaveEventBtn").on("click", function() {
        const payload = {
            event_id: $("#modalEventId").val(),
            event_name: $("#modalEventName").val(),
            venue_name: $("#modalVenueName").val(),
            venue_location: $("#modalVenueLocation").val(),
            event_date: $("#modalEventDate").val(),
            event_time: $("#modalEventTime").val(),
            image_url: $("#modalImageUrl").val(),
            ticket_url: $("#modalTicketUrl").val(),
            max_ticket_budget: $("#modalBudgetInput").val(),
            ticket_quantity: $("#modalQtyInput").val(),
            priority: $("#modalPriorityInput").val(),
            notes: $("#modalNotesInput").val()
        };

        $.ajax({
            url: "/api/events/add/",
            type: "POST",
            headers: { "X-CSRFToken": getCookie("csrftoken") },
            contentType: "application/json",
            data: JSON.stringify(payload),
            success: function() {
                bootstrap.Modal.getInstance(document.getElementById('saveEventModal')).hide();
                if (activeSaveBtn) {
                    activeSaveBtn.removeClass("btn-primary open-save-modal")
                                 .addClass("btn-success")
                                 .html('<i class="bi bi-check-circle"></i> Saved')
                                 .prop("disabled", true);
                }
                window.SAVED_EVENT_IDS.push(payload.event_id);
            },
            error: function(xhr) {
                alert(xhr.responseJSON?.message || "Could not save event.");
            }
        });
    });
});