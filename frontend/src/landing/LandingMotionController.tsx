import { useLandingMotion } from './landingMotion'

interface LandingMotionProps {
  onStageChange: (stage: 'claim' | 'prove' | 'defend' | 'plan' | 'place') => void
}

export function LandingMotion({ onStageChange }: LandingMotionProps) {
  useLandingMotion(onStageChange)
  return null
}
