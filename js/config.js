'use strict';

const SITE_CONFIG = Object.freeze({
  /* Contact — fill in real values (see README → "Go-live checklist") */
  /* ⚠ SAMPLE VALUES (marked SAMPLE) — replace every one before going live.
     tools/check_site.py warns while any SAMPLE value is still here. */
  phone: '+8801700000000', // SAMPLE
  whatsapp: '8801700000000', // SAMPLE (digits only, with country code)
  email: 'info@example.com', // SAMPLE public contact e-mail (form delivery uses emailjs.toEmail below)
  address: 'বাড়ি ১২, রোড ৫, ধানমন্ডি, ঢাকা-১২০৫', // SAMPLE
  mapEmbedUrl: 'https://www.google.com/maps?q=Dhanmondi,Dhaka&output=embed', // SAMPLE — use "Share → Embed a map" URL of the real office
  social: Object.freeze({
    facebook: 'https://www.facebook.com/',
    youtube: 'https://www.youtube.com/',
  }), // SAMPLE

  reviewsVerified: true, // SAMPLE: data/reviews.js holds 28 made-up feedbacks — replace with real ones, or set false to hide
  credentialsVerified: true, // SAMPLE: certificates are shown with sample images — verify, replace assets/cert-*.jpg, or set false

  /* Pictures a visitor attaches to a feedback (needs ONE-TIME setup — see docs/IMAGE-UPLOAD.md).
       'cloudinary' : free Cloudinary account; the e-mail carries the picture LINKS (works with free EmailJS)
       'emailjs'    : pictures are attached to the e-mail (needs a PAID EmailJS plan + template attachments)
       'off'        : picker still shown, text only
     Until configured, the picker tells the visitor that pictures cannot be sent yet. */
  imageUpload: Object.freeze({
    max: 3,
    mode: 'cloudinary',
    cloudinary: Object.freeze({ cloudName: '', uploadPreset: '', folder: 'feedback' }), // ← fill in
    maxDimension: 1600,
    emailjsParamPrefix: 'feedback_image_', // mode 'emailjs': template variables feedback_image_1, _2, _3
    emailjsBudgetBytes: 330000, // mode 'emailjs': total picture bytes per e-mail (Personal plan = 500 KB incl. base64)
  }),

  emailjs: Object.freeze({
    publicKey: 'off2fO4OdEsS111Xk',
    serviceId: 'service_m13lrbx',
    templateId: 'template_3lijeq6',
    toEmail: 'classr489@gmail.com',
  }),
});
