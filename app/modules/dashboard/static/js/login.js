/** Login page controller — uses /api/v1/auth/login with session cookies + CSRF. */
document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) window.lucide.createIcons();

  const form = document.getElementById("loginForm");
  const emailInput = document.getElementById("loginEmail");
  const passwordInput = document.getElementById("loginPassword");
  const toggleBtn = document.getElementById("togglePasswordBtn");
  const errorBox = document.getElementById("loginError");
  const submitBtn = document.getElementById("loginSubmitBtn");
  const spinner = document.getElementById("loginSpinner");
  const btnText = document.getElementById("loginBtnText");

  toggleBtn.addEventListener("click", () => {
    const isPassword = passwordInput.type === "password";
    passwordInput.type = isPassword ? "text" : "password";
    toggleBtn.setAttribute("aria-label", isPassword ? "Hide password" : "Show password");
    toggleBtn.innerHTML = `<i data-lucide="${isPassword ? "eye-off" : "eye"}" style="width:16px;height:16px;"></i>`;
    if (window.lucide) window.lucide.createIcons();
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    errorBox.classList.add("d-none");
    form.classList.add("was-validated");

    if (!form.checkValidity()) return;

    submitBtn.disabled = true;
    spinner.classList.remove("d-none");
    btnText.textContent = "Signing in...";

    try {
      await window.AutoFlowAPI.post("/auth/login", {
        email: emailInput.value.trim(),
        password: passwordInput.value,
      });
      window.location.href = "/dashboard";
    } catch (err) {
      errorBox.textContent = err.message || "Invalid email or password.";
      errorBox.classList.remove("d-none");
      submitBtn.disabled = false;
      spinner.classList.add("d-none");
      btnText.textContent = "Sign In";
    }
  });
});
