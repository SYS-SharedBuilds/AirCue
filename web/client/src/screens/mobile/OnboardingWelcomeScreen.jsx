import React from 'react';
import AirCueLogo from '../../components/AirCueLogo.jsx';
import MobileHeader from '../../components/MobileHeader.jsx';

const COPY = {
  en: {
    headerTitle: 'Onboarding Setup',
    badge: 'Outdoor School Grounds',
    headline: 'Let’s set up your school’s air voice',
    subtitle:
      'Bilingual voice advisories for outdoor AQI and heat during assembly, PT, recess, and dismissal.',
    roadmapLabel: '5-Step Setup',
    steps: ['Device', 'Location', 'Voice', 'Test', 'Done'],
    startBtn: 'Start setup',
    alreadyBtn: 'I already set this up',
    disclaimer: 'Precautionary guidance, not a certified safety device.',
  },
  hi: {
    headerTitle: 'ऑनबोर्डिंग सेटअप',
    badge: 'स्कूल का बाहरी परिसर',
    headline: 'आइए आपके स्कूल की एयर वॉइस सेट करें',
    subtitle:
      'असेंबली, पीटी, रीसेस और छुट्टी के समय बाहरी AQI और गर्मी के लिए द्विभाषी वॉइस सलाह।',
    roadmapLabel: '5-चरणीय सेटअप',
    steps: ['डिवाइस', 'स्थान', 'आवाज़', 'परीक्षण', 'पूर्ण'],
    startBtn: 'सेटअप शुरू करें',
    alreadyBtn: 'मैंने इसे पहले ही सेट कर लिया है',
    disclaimer: 'एहतियाती मार्गदर्शन, प्रमाणित सुरक्षा उपकरण नहीं।',
  },
};

export default function OnboardingWelcomeScreen({
  lang = 'en',
  onToggleLang,
  onStartSetup,
  onAlreadySetup,
}) {
  const t = COPY[lang] || COPY.en;

  return (
    <div className="bg-surface text-on-surface font-body-md text-body-md flex flex-col min-h-screen">
      <MobileHeader title={t.headerTitle} lang={lang} onToggleLang={onToggleLang} />

      <main className="flex flex-col relative w-full max-w-md mx-auto px-margin-mobile pt-16 pb-safe bg-surface flex-1">
        <div className="flex flex-col w-full gap-space-lg py-space-md">
          <section className="flex flex-col items-center text-center bg-surface-container-lowest rounded-xl p-space-lg shadow-sm">
            <div className="relative flex items-center justify-center mb-space-lg">
              <div className="relative w-24 h-24 rounded-xl bg-surface-container-low flex items-center justify-center p-space-sm shadow-sm">
                <AirCueLogo className="w-full h-full object-contain rounded-lg" />
              </div>
            </div>

            <div className="inline-flex items-center gap-space-xs px-space-sm py-space-xs rounded-full bg-secondary-container text-on-secondary-container mb-space-md">
              <span
                className="material-symbols-outlined text-[16px]"
                style={{ fontVariationSettings: "'FILL' 1" }}
              >
                campaign
              </span>
              <span className="font-label-sm text-label-sm uppercase">{t.badge}</span>
            </div>

            <h1 className="font-headline-lg-mobile text-headline-lg-mobile text-on-surface mb-space-sm">
              {t.headline}
            </h1>

            <p className="font-body-md text-body-md text-on-surface-variant max-w-sm">
              {t.subtitle}
            </p>
          </section>

          <section
            aria-label="Setup Roadmap"
            className="flex flex-col bg-surface-container-low rounded-xl p-space-md shadow-sm"
          >
            <div className="flex items-center justify-between mb-space-md">
              <span className="font-label-sm text-label-sm text-on-surface-variant uppercase">
                {t.roadmapLabel}
              </span>
            </div>

            <div className="relative flex items-start justify-between gap-space-xs">
              <div className="absolute top-4 left-4 right-4 h-1 bg-surface-container-highest rounded-full" />
              <div className="absolute top-4 left-4 w-1/5 h-1 bg-primary rounded-full" />

              {t.steps.map((label, idx) => {
                const isActive = idx === 0;
                return (
                  <div
                    key={label}
                    className="relative flex flex-col items-center text-center w-1/5 min-w-0"
                  >
                    <div
                      className={`w-8 h-8 rounded-full flex items-center justify-center mb-space-xs ${
                        isActive
                          ? 'bg-primary text-on-primary shadow-sm'
                          : 'bg-surface-container-highest text-on-surface-variant'
                      }`}
                    >
                      <span className="font-label-sm text-label-sm">{idx + 1}</span>
                    </div>
                    <span
                      className={`font-label-sm text-label-sm truncate w-full ${
                        isActive ? 'text-primary' : 'text-on-surface-variant'
                      }`}
                    >
                      {label}
                    </span>
                  </div>
                );
              })}
            </div>
          </section>

          <section className="flex flex-col gap-space-sm pt-space-xs">
            <button
              type="button"
              onClick={onStartSetup}
              className="w-full min-h-[48px] px-space-lg py-space-sm rounded-lg bg-primary-container text-on-primary font-label-lg text-label-lg flex items-center justify-center gap-space-sm shadow-md active:scale-[0.98] transition-transform"
            >
              <span>{t.startBtn}</span>
              <span className="material-symbols-outlined text-[20px]">arrow_forward</span>
            </button>

            <button
              type="button"
              onClick={onAlreadySetup}
              className="w-full min-h-[48px] px-space-lg py-space-sm rounded-lg bg-surface-container-lowest text-primary font-label-lg text-label-lg flex items-center justify-center gap-space-sm shadow-sm active:scale-[0.98] transition-transform"
            >
              <span className="material-symbols-outlined text-[20px]">check_circle</span>
              <span>{t.alreadyBtn}</span>
            </button>
          </section>

          <footer className="flex items-center justify-center gap-space-xs text-center px-space-md pt-space-xs">
            <span className="material-symbols-outlined text-[16px] text-on-surface-variant shrink-0">
              info
            </span>
            <p className="font-body-sm text-body-sm text-on-surface-variant">
              {t.disclaimer}
            </p>
          </footer>
        </div>
      </main>
    </div>
  );
}
