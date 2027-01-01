import { useGSAP } from '@gsap/react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import Lenis from 'lenis'
import { prefersStaticExperience } from './landingPreferences'

gsap.registerPlugin(ScrollTrigger)

const stages = ['claim', 'prove', 'defend', 'plan', 'place'] as const

export function useLandingMotion(
  onStageChange: (stage: (typeof stages)[number]) => void,
): void {
  useGSAP(() => {
    if (prefersStaticExperience() || typeof ResizeObserver === 'undefined') return

    const lenis = new Lenis({ autoRaf: false, lerp: 0.09 })
    const onTick = (time: number) => lenis.raf(time * 1000)
    const onScroll = () => ScrollTrigger.update()
    lenis.on('scroll', onScroll)
    gsap.ticker.add(onTick)
    gsap.ticker.lagSmoothing(0)

    const triggers = stages.map((stage) =>
      ScrollTrigger.create({
        trigger: `#${stage}`,
        start: 'top 55%',
        end: 'bottom 55%',
        onEnter: () => onStageChange(stage),
        onEnterBack: () => onStageChange(stage),
      }),
    )
    const reveal = gsap.utils.toArray<HTMLElement>('.story-copy')
    const tweens = reveal.map((element) =>
      gsap.fromTo(
        element,
        { y: 16 },
        {
          y: 0,
          duration: 0.7,
          ease: 'power3.out',
          scrollTrigger: {
            trigger: element,
            start: 'top 78%',
            toggleActions: 'play none none reverse',
          },
        },
      ),
    )

    return () => {
      tweens.forEach((tween) => tween.scrollTrigger?.kill())
      tweens.forEach((tween) => tween.kill())
      triggers.forEach((trigger) => trigger.kill())
      gsap.ticker.remove(onTick)
      lenis.destroy()
    }
  }, { dependencies: [onStageChange], revertOnUpdate: true })
}
