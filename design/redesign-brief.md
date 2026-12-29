# ALERTME — COMPLETE PRODUCT UI/UX REDESIGN

Act as a senior product designer, frontend architect and experienced SaaS developer. I want you to transform my existing AlertMe project into a professional, production-quality agricultural intelligence and veld-fire monitoring platform for Zimbabwe.

This is not a request to make minor CSS improvements. I want a complete visual and user-experience redesign while preserving and improving the existing working functionality.

## 1. UNDERSTAND THE PRODUCT

AlertMe is a Zimbabwe-focused veld-fire early-warning system.

It uses:
- NASA satellite fire detection data.
- Historical fire occurrence data.
- Weather information.
- Machine-learning predictions.

It forecasts which geographical areas may face elevated veld-fire risk during the coming week.

It presents risk information through a geographical map and provides accessible fire-prevention warnings in English and Shona.

Its intended users include:
- Smallholder farmers.
- Commercial farmers.
- Agricultural extension officers.
- Environmental organisations.
- Community fire-prevention groups.

The product must feel like a real environmental intelligence platform, not a university assignment or a generic AI-generated dashboard.

## 2. FIRST: AUDIT MY EXISTING PROJECT

Before changing anything:

1. Inspect the entire existing project structure.
2. Identify the framework, existing components, styles, routing and dependencies.
3. Understand how the current authentication and database work.
4. Identify the existing NASA data integration, weather data, prediction model and map implementation.
5. Identify existing functionality that must be preserved.
6. Identify incomplete features and placeholders.

Do not delete working functionality or replace actual data integrations with dummy implementations.

Give me a short implementation plan before making major changes.

## 3. DESIGN INSPIRATION

Study the design principles of:

- https://palsa.co.zw/
- https://www.medorange.com/doctor

I particularly like:
- Professional navigation.
- Clean layouts and generous spacing.
- Strong typography.
- Real photographs illustrating the product.
- Visual demonstrations of how the platform works.
- Beautifully structured cards.
- Consistent colours.
- Professional dashboards.
- Responsive mobile experiences.

Do not copy their branding, logos or exact layouts.

Create a distinctive visual identity for AlertMe.

## 4. VISUAL IDENTITY

Use a consistent agricultural and environmental colour system:

Primary forest green: #153B2D
Secondary green: #286348
Light background: #F4F2EA
White: #FFFFFF
Fire orange: #E78A32
Very high fire risk: #C83D32
Medium risk: #F4C542
Low risk: #75A843

Use:
- Modern professional typography.
- Consistent border radii.
- Subtle shadows.
- Beautiful spacing.
- Clear visual hierarchy.
- Professional icons such as Lucide.
- Smooth but restrained transitions.

Avoid:
- Random emojis.
- Excessive gradients.
- Too many colours.
- Overcrowded cards.
- Generic AI dashboard templates.
- Unnecessary decorative elements.
- Oversized headings everywhere.

## 5. REAL PHOTOGRAPHY — VERY IMPORTANT

The current interface looks artificial because it has almost no real visual content.

I want genuine photographic assets.

Find and integrate relevant, properly licensed photographs showing:

1. Zimbabwean rural landscapes.
2. Dry African grasslands during fire season.
3. Veld fires spreading through grassland.
4. African farmers working in agricultural fields.
5. Agricultural extension officers interacting with communities.
6. Satellite imagery showing fire detections.
7. Environmental monitoring and wildfire prevention.

Use Unsplash, Pexels, Wikimedia Commons or other legitimate image sources.

For satellite imagery, use genuine NASA Earth observation resources where appropriate.

Create an organised local asset directory:

public/
  images/
    hero/
    landscapes/
    veld-fires/
    farmers/
    satellite/
    illustrations/

Download and store the selected images locally rather than relying on fragile external image URLs.

Use high-resolution photographs with appropriate cropping and responsive sizing.

Do not use AI-generated photographs as substitutes for documentary imagery.

Do not use random images that have no relationship to the content.

Use meaningful alt text and ensure images do not compromise loading performance.

If a suitable Zimbabwe-specific image cannot be found, do not misrepresent another country's landscape as Zimbabwe.

## 6. BUILD A PROFESSIONAL PUBLIC LANDING PAGE

Create a complete landing page with the following sections:

A. Navigation
- AlertMe logo.
- Home.
- How It Works.
- Fire Risk Map.
- About.
- Resources.
- Sign In.
- Get Started.

B. Hero section

Use a beautiful, authentic photograph of Zimbabwean grassland or farmland.

Headline:

"Know the risk. Protect your land."

Supporting text:

"Weekly veld-fire risk intelligence for Zimbabwean communities, powered by satellite observations and weather data."

Buttons:
- Explore Fire Risk Map.
- How AlertMe Works.

Include a visually attractive product preview showing a real map interface.

C. How AlertMe Works

Create three illustrated steps:

1. Monitor: Satellite observations identify historical and recent fire activity.
2. Predict: Weather and historical patterns inform weekly fire-risk forecasts.
3. Alert: Farmers and communities receive understandable warnings and prevention guidance.

Use genuine photographs or carefully designed technical illustrations.

D. Fire Risk Map Preview

Show a large map of Zimbabwe with geographical boundaries, district names and colour-coded fire-risk zones.

E. Why AlertMe Matters

Explain the importance of early warning, community awareness and fire prevention.

F. Who Uses AlertMe?

Create attractive sections for:
- Farmers.
- Agricultural officers.
- Environmental organisations.
- Local communities.

G. Mobile App Preview

Show realistic smartphone mockups displaying AlertMe's actual interface.

H. Footer

Include About, Contact, Privacy Policy, Resources and relevant disclaimers.

## 7. REDESIGN THE AUTHENTICATED DASHBOARD

Create a professional environmental intelligence dashboard.

Use a persistent left sidebar on desktop.

Navigation:

- Overview
- Fire Risk Map
- Alerts
- Weather Intelligence
- Fire Reports
- Community Reports
- Prevention Resources
- Settings

Dashboard overview:

A. Header
- Welcome message.
- Selected district or location.
- Current date.
- Language selector.
- Notification centre.
- User profile.

B. Key statistics

Display useful metrics:
- High-risk districts.
- Satellite fire detections.
- Areas affected historically.
- Forecast period.
- Latest data update.

Do not invent live statistics.

C. Main geographical map

This must be one of the most important parts of the application.

Use an appropriate interactive mapping library such as Leaflet or MapLibre, depending on the existing project.

Include:
- Zimbabwe geographical boundaries.
- District boundaries where available.
- Fire-risk overlays.
- Satellite fire detection markers.
- Map zoom controls.
- Layer selection.
- Risk-level legend.
- District selection.
- Clickable map regions.

Use real data wherever available.

D. Fire-risk forecast

Show the upcoming seven-day forecast with clear risk levels.

Allow users to explore individual days and districts.

E. Recent alerts

Show:
- District.
- Risk level.
- Date.
- Short explanation.
- Recommended action.

F. Weather intelligence

Show relevant weather indicators:
- Temperature.
- Humidity.
- Wind speed.
- Rainfall.

Explain how these conditions relate to fire risk.

G. Recent reports

Include historical fire observations and community-submitted reports, clearly distinguishing confirmed satellite detections from unverified reports.

## 8. SHONA AND ENGLISH SUPPORT

Create a proper language switcher.

Every important farmer-facing warning should be available in both English and Shona.

Use natural, understandable Shona rather than literal machine translations.

Make the interface accessible to people who may not be comfortable with technical terminology.

## 9. ADD USEFUL FUNCTIONALITY

I want the platform to become genuinely useful, not just visually attractive.

Implement the following where the existing architecture and available data support them:

1. Interactive Zimbabwe fire-risk map.
2. Seven-day risk forecast.
3. District-based filtering.
4. Historical fire-report exploration.
5. Weather intelligence.
6. Community fire-report submission.
7. Shona and English alerts.
8. Alert history and notification management.
9. Downloadable fire-risk reports.
10. Fire-prevention educational resources.
11. Responsive mobile navigation.
12. User profile and settings.

For community reporting, include fields for location, date, description and optional photograph.

Never present unverified reports as confirmed fires.

Do not simulate successful submissions, notifications or predictions if the backend does not actually support them.

## 10. MOBILE APPLICATION EXPERIENCE

The application must work beautifully on smartphones.

Do not simply shrink the desktop dashboard.

Design a separate mobile-friendly experience with:

- Compact header.
- Prominent current risk alert.
- Interactive map.
- Weather summary.
- Recent alerts.
- Clear Shona guidance.
- Bottom navigation.
- Large touch-friendly controls.

Ensure the map remains usable on small screens.

## 11. TECHNICAL AND QUALITY REQUIREMENTS

- Preserve existing backend functionality.
- Reuse existing APIs and model integrations.
- Build reusable components.
- Maintain a clean project structure.
- Use responsive layouts.
- Optimise photographs.
- Implement proper loading and error states.
- Avoid unnecessary dependencies.
- Ensure accessibility and readable contrast.
- Test all navigation and interactions.
- Test desktop, tablet and mobile layouts.
- Do not introduce broken links or non-functional buttons.

If a feature requires an unavailable API or backend, identify the missing dependency instead of pretending it works.

Clearly distinguish real observations, historical data and model-generated forecasts.

Include an appropriate warning that forecasts are experimental and must not be used as the sole basis for deciding when to burn.

## 12. IMPLEMENTATION APPROACH

Work in stages:

Stage 1: Audit the existing application and identify functionality to preserve.

Stage 2: Establish the design system, typography, colours and image assets.

Stage 3: Build the public landing page.

Stage 4: Redesign the desktop dashboard.

Stage 5: Build the mobile experience.

Stage 6: Integrate existing maps, predictions, weather and reporting functionality.

Stage 7: Test the entire application and fix issues.

Do not stop after creating a static visual mockup.

I want a functioning application with real interactions.

The final result should look like a professionally funded African climate-tech startup product, with the visual quality of a mature SaaS platform.

Make deliberate design decisions. Prioritise usability, authenticity, visual storytelling and technical reliability over adding unnecessary decoration.

Start by auditing my existing project. Do not overwrite my working code before understanding it.