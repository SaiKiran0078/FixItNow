/** Plain-language instructions, shared by the Home section and the full "How it works" page. */
export const HOW_STEPS = {
  customer: [
    { icon: "search", title: "Find the right help", text: "Search by service and location. Explore professionals who match your needs.", tip: "Type the problem, like “tap leaking”, or tap a service." },
    { icon: "calendar-check", title: "Pick your time", text: "Review availability and choose an appointment that works for you.", tip: "Choose a date, a start time and your address, then send the request." },
    { icon: "message-circle", title: "Stay in the loop", text: "Follow booking updates and coordinate with your professional.", tip: "Open My bookings to see the status and send messages." },
    { icon: "star", title: "Share your experience", text: "Leave feedback once the service is complete.", tip: "Rate the job from My bookings. It helps your neighbours choose." },
  ],
  provider: [
    { icon: "briefcase-business", title: "List your service", text: "Tell customers what you do, what you charge and where you work.", tip: "Press List your service and follow four short steps." },
    { icon: "clock", title: "Set your hours", text: "Choose the days and times you take jobs.", tip: "Add days off any time from My service." },
    { icon: "bell", title: "Answer requests", text: "Confirm or decline each booking request.", tip: "Reply before the start time, or the request expires." },
    { icon: "wallet", title: "Finish and get paid", text: "Mark the job completed and track your earnings.", tip: "Every completed job has an itemised invoice." },
  ],
};

export const BOOKING_JOURNEY = [
  ["You send a request", "Pick a free time slot"],
  ["The pro confirms", "You get a notification"],
  ["Work gets done", "Chat and track the visit"],
  ["Invoice and review", "Everything in one place"],
];

export const FAQS = [
  ["Do I need an account to search?", "No. Anyone can search and read profiles. You need a customer account to book or ask for a quote."],
  ["How much will I pay?", "You see the hourly rate and an estimate with GST before you send a request. The final bill is for the hours actually worked."],
  ["Can I cancel a booking?", "Yes. A pending request can be cancelled any time before it starts. A confirmed booking has a cut-off shortly before the start time."],
  ["What if I need a custom estimate?", "Use Request a quote, add photos of the problem and compare written quotes."],
  ["Can one account both book and offer services?", "No. An account is either a customer or a professional. Use a different email for the second one."],
  ["How do I get a Verified badge?", "After listing your service, submit a verification request from My service. A reviewer checks it before the badge appears."],
];
