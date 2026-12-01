import React from 'react';
import AirCueLogo from './AirCueLogo.jsx';

export default function MobileHeader({
  title = 'Onboarding Setup',
  lang = 'en',
  onToggleLang,
  onBack,
}) {
  return (
    <header className="fixed top-0 left-0 right-0 w-full z-50 bg-surface/80 backdrop-blur-xl pt-safe shadow-[0_1px_8px_rgba(0,0,0,0.04)]">
      <div className="h-16 px-margin-mobile flex items-center justify-between gap-space-sm max-w-md mx-auto">
        <div className="flex items-center gap-space-sm min-w-0">
          {onBack ? (
            <button
              type="button"
              onClick={onBack}
              aria-label="Go Back"
              className="min-h-[44px] min-w-[44px] -ml-2 rounded-full flex items-center justify-center text-on-surface hover:bg-surface-container-highest transition-colors"
            >
              <span className="material-symbols-outlined text-[22px]">arrow_back</span>
            </button>
          ) : (
            <AirCueLogo className="h-8 w-auto object-contain shrink-0" />
          )}
          <span className="font-headline-sm text-headline-sm text-on-surface truncate">
            {title}
          </span>
        </div>

        <div className="flex items-center gap-space-sm shrink-0">
          <button
            type="button"
            aria-label="Toggle Language"
            onClick={() => onToggleLang?.(lang === 'en' ? 'hi' : 'en')}
            className="min-h-[44px] px-space-sm rounded-full bg-surface-container-highest flex items-center gap-space-xs font-label-sm text-label-sm text-on-surface hover:bg-surface-dim transition-colors"
          >
            <span
              className={`px-space-sm py-space-xs rounded-full transition-colors ${
                lang === 'en'
                  ? 'bg-primary-container text-on-primary-container'
                  : 'text-on-surface-variant'
              }`}
            >
              EN
            </span>
            <span
              className={`px-space-sm py-space-xs rounded-full transition-colors ${
                lang === 'hi'
                  ? 'bg-primary-container text-on-primary-container'
                  : 'text-on-surface-variant'
              }`}
            >
              हिन्दी
            </span>
          </button>

          <div
            className="w-8 h-8 rounded-full bg-primary flex items-center justify-center"
            aria-label="Profile"
          >
            <span className="material-symbols-outlined text-on-primary text-[18px]">
              person
            </span>
          </div>
        </div>
      </div>
    </header>
  );
}
