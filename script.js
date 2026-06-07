const menuButton = document.getElementById("menuButton");
const nav = document.getElementById("nav");
const leadForm = document.getElementById("leadForm");
const formStatus = document.getElementById("formStatus");

menuButton.addEventListener("click", () => {
  nav.classList.toggle("open");
});

document.querySelectorAll(".nav a").forEach((link) => {
  link.addEventListener("click", () => {
    nav.classList.remove("open");
  });
});

const revealObserver = new IntersectionObserver((entries) => {
  entries.forEach((entry) => {
    if (entry.isIntersecting) {
      entry.target.classList.add("visible");
    }
  });
}, {
  threshold:0.15
});

document.querySelectorAll(".reveal").forEach((element) => {
  revealObserver.observe(element);
});

const countObserver = new IntersectionObserver((entries) => {
  entries.forEach((entry) => {
    if (!entry.isIntersecting || entry.target.dataset.done) {
      return;
    }

    entry.target.dataset.done = "true";
    const target = Number(entry.target.dataset.count);
    const suffix = target === 100 ? "%" : "";
    let current = 0;
    const step = Math.max(1, Math.ceil(target / 45));

    const timer = setInterval(() => {
      current += step;

      if (current >= target) {
        current = target;
        clearInterval(timer);
      }

      entry.target.textContent = `${current}${suffix}`;
    }, 24);
  });
}, {
  threshold:0.7
});

document.querySelectorAll("[data-count]").forEach((counter) => {
  countObserver.observe(counter);
});

leadForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const formData = new FormData(leadForm);
  const payload = Object.fromEntries(formData.entries());

  formStatus.textContent = "Sending your inquiry...";
  formStatus.className = "form-status";

  leadForm.querySelector(".submit-button").disabled = true;

  try {
    const response = await fetch("/api/leads", {
      method:"POST",
      headers:{
        "Content-Type":"application/json"
      },
      body:JSON.stringify(payload)
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.error || "Something went wrong.");
    }

    formStatus.textContent = "Inquiry saved. Open /admin to see it in your database.";
    formStatus.classList.add("success");
    leadForm.reset();
  } catch (error) {
    formStatus.textContent = error.message;
    formStatus.classList.add("error");
  } finally {
    leadForm.querySelector(".submit-button").disabled = false;
  }
});
