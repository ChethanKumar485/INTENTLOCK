export interface DemoPreset {
  id: string;
  label: string;
  badge: string;
  text: string;
}

export const DEMO_PRESETS: DemoPreset[] = [
  {
    id: 'bakery',
    label: 'Bakery Website (PPTX Demo)',
    badge: 'Vague',
    text: 'Build a modern website quickly for my bakery.',
  },
  {
    id: 'mobile',
    label: 'Mobile App',
    badge: 'Incomplete',
    text: 'We need a clean iOS and Android app for booking fitness classes. Users should sign up, view schedules, and maybe get push notifications. Target launch is soon.',
  },
  {
    id: 'ecommerce',
    label: 'E-Commerce Store',
    badge: 'Scope Risk',
    text: 'Build an online store similar to minimalist apparel brands with product catalog, shopping cart, Stripe checkout, and a few info pages. Budget is affordable and we need it ASAP.',
  },
  {
    id: 'portfolio',
    label: 'Portfolio Website',
    badge: 'Design-Heavy',
    text: 'Create an attractive, sleek portfolio website for my architecture studio with a contact form and project gallery. We don\'t have the copy or photos ready yet.',
  },
  {
    id: 'bms',
    label: 'Business Management / AI',
    badge: 'Acceptance Gap',
    text: 'We need an AI invoice extraction pipeline and management system running inside our Azure environment. It should pull vendor name, total, and invoice date from PDFs and improve accuracy in 3 weeks.',
  },
  {
    id: 'contradiction',
    label: 'Static + Auth Contradiction',
    badge: 'Conflict',
    text: 'Build a strictly static website with zero backend for our B2B portal, but include user login, Stripe payment processing, and an admin dashboard. Fixed budget is $600 and final launch is next Tuesday.',
  },
];
