// Client-side UI helpers for Digital Land Acquisition System

document.addEventListener("DOMContentLoaded", function () {
    // Mobile navigation toggle
    const navToggle = document.getElementById("navToggle");
    const navLinks = document.getElementById("navLinks");

    if (navToggle && navLinks) {
        navToggle.addEventListener("click", function () {
            navLinks.classList.toggle("open");
        });
    }

    // Dismissible flash alert buttons
    const closeButtons = document.querySelectorAll(".alert-close");
    closeButtons.forEach(function (btn) {
        btn.addEventListener("click", function () {
            const alertBox = btn.closest(".alert");
            if (alertBox) {
                alertBox.remove();
            }
        });
    });

    // Client-side password match check for registration / user creation forms
    const passwordForm = document.querySelector("form[data-check-passwords='true']");
    if (passwordForm) {
        passwordForm.addEventListener("submit", function (event) {
            const pwd = passwordForm.querySelector("input[name='password']");
            const confirmPwd = passwordForm.querySelector("input[name='confirm_password']");
            if (pwd && confirmPwd && pwd.value !== confirmPwd.value) {
                event.preventDefault();
                alert("Password and Confirm Password do not match.");
                confirmPwd.focus();
            }
        });
    }
});
