import { useRef } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { ArrowRight, Calendar, ChartNoAxesColumnIncreasing, ChevronRight, House, Landmark,
  LockKeyhole, LogOut, Menu, Sparkles, UserRound, UsersRound, X } from 'lucide-react'
import type { Identity, Profile } from './api'
import { Drives, useCatalogue } from './Drives'

export function Brand() {
  return <div className="brand">
    <svg viewBox="0 0 64 64" aria-hidden="true">
      <path d="M49 13A24 24 0 1 0 54 20M32 1V8M32 56V63M1 32H8" stroke="currentColor" strokeWidth="2" fill="none" />
      <path d="M14 30L52 13L33 50L32 32Z" fill="currentColor" />
    </svg>
    PlacePilot AI
  </div>
}

function Navigation({ close, saved }: { close?: () => void; saved: boolean }) {
  const home = useLocation().pathname === '/dashboard'
  return <nav aria-label="Student">
    <Link to="/dashboard" aria-current={home ? 'page' : undefined} onClick={() => { close?.(); window.scrollTo(0, 0) }}>
      <House />Home
    </Link>
    <Link to="/drives" aria-current={!home ? 'page' : undefined} onClick={close}><Landmark />Company drives</Link>
    {saved ? <Link to="/assessment" onClick={close}><Calendar />My drive</Link>
      : <span aria-disabled="true"><Calendar />My drive<LockKeyhole aria-label="Unavailable" /></span>}
    <Link to="/mentor" onClick={close}><UsersRound />Mentor</Link>
    <a href="/dashboard#progress" onClick={close}><ChartNoAxesColumnIncreasing />Progress</a>
    <Link to="/profile" onClick={close}><UserRound />Profile</Link>
    <Link to="/logout" onClick={close}><LogOut />Sign out</Link>
  </nav>
}

function Books() {
  return <svg viewBox="0 0 300 100" aria-hidden="true" className="books">
    <path d="M0 94A84 84 0 0 1 165 94" fill="#ece9d8" />
    <path d="M20 94Q56 46 111 89Q184 9 239 94" fill="#dedcc5" />
    <ellipse cx="193" cy="94" rx="104" ry="4" fill="#d3c8ad" />
    <path d="M123 94Q126 50 157 11" stroke="#5b6832" fill="none" />
    {[[126,80,-60],[130,68,43],[135,55,-45],[141,43,60],[147,31,-35],[154,20,26]].map(([x,y,r]) =>
      <path key={y} transform={'translate('+x+' '+y+') rotate('+r+')'} d="M0 0Q-10 -10 0 -20Q10 -10 0 0" fill="#67713a" />)}
    {[0,1].map(i => <g key={i} transform={'translate('+(144+15*i)+' '+(76-18*i)+')'}>
      <rect width="114" height="18" rx="7" fill={i ? '#51552c' : '#82703c'} />
      <path d="M115 2H50Q44 9 50 16H115Q112 9 115 2" fill="#fff3d9" />
      <path d="M55 8H111M51 12H110" stroke="#e8d8b7" />
    </g>)}
  </svg>
}

export function Dashboard({ user, profile, onError }: {
  user: Identity; profile: Profile; onError: (error: unknown) => void
}) {
  const home = useLocation().pathname === '/dashboard'
  const state = useCatalogue(onError)
  const saved = state.data?.selection
  const active = Boolean(saved?.available)
  const drawer = useRef<HTMLDialogElement>(null)
  const overview = useRef<HTMLDialogElement>(null)
  const openGuide = () => overview.current?.showModal()
  return <div className="workspace">
    <aside className="rail"><Brand /><Navigation saved={active} /></aside>
    <dialog className="drawer" ref={drawer} aria-label="Navigation">
      <button className="close" aria-label="Close navigation" onClick={() => drawer.current?.close()}><X /></button>
      <Brand /><Navigation saved={active} close={() => drawer.current?.close()} />
    </dialog>
    <main className="dashboard">
      <header className="topbar">
        <button className="menu" aria-label="Open navigation" onClick={() => drawer.current?.showModal()}><Menu /></button>
        <Brand />
        <span className="crumb"><House /><ChevronRight />{home ? 'Your preparation' : 'Company drives'}</span>
        <span className="greeting">Welcome, {user.full_name.split(' ')[0]}<span> · Class of {profile.graduation_year}</span></span>
        {home ? <Link className="btn" to={active ? '/assessment' : '/drives'}>View drive <ArrowRight /></Link>
          : <Link className="btn" to="/dashboard">Home <ArrowRight /></Link>}
      </header>
      {!home ? <Drives state={state} user={user} profile={profile} onError={onError} /> : <>
      <p className="eyebrow">Your placement journey</p>
      <section className="hero">
        <h1 tabIndex={-1}>Your next<br />opportunity<br />starts here.</h1>
        <p>Prepare for your target company, one round at a time.</p>
        <Link className="btn gold" to="/drives">{active ? 'Change your target' : 'Choose your target'}</Link>
      </section>
      <div className="cards">
        <section className="drives card" id="drives" tabIndex={-1}>
          <h2>Explore company drives</h2>
          <Drives state={state} user={user} profile={profile} onError={onError} compact />
        </section>
        <section className="journey card">
          <h2>Your placement journey</h2>
          <ol><li>{active ? 'Target saved' : 'Select a target'}</li><li>Simulate the drive</li><li>Prepare with your mentor</li><li>Reassess on fresh material</li></ol>
          <button className="guide-link" onClick={openGuide}>How drives work</button>
        </section>
        <section className="progress card" id="progress" tabIndex={-1}>
          <h2>Your progress</h2>
          <div><Books /><div className="progress-links">
            <Link className="guide-link" to="/preparation">My preparation</Link>
            <Link className="guide-link" to="/assessment">View assessment history</Link>
          </div></div>
        </section>
        <section className="mentor card" id="mentor" tabIndex={-1}>
          <Sparkles /><div><h2>Your personal mentor</h2><Link className="guide-link" to="/mentor">Open mentor</Link></div>
        </section>
      </div>
      </>}
    </main>
    <dialog className="guide" ref={overview} aria-labelledby="guide-title">
      <button className="close" aria-label="Close guide" onClick={() => overview.current?.close()}><X /></button>
      <p className="eyebrow">Drive guide</p><h2 id="guide-title">How drives work</h2>
      <p>Choose a preparation goal. Practice assessments will become available after content and evaluation review.</p>
      <ol>
        <li><strong>Choose a company and role.</strong> Review the drive structure and the sources behind it.</li>
        <li><strong>Simulate each round.</strong> See which answers and timing patterns explain where you struggled.</li>
        <li><strong>Practise specific skills.</strong> Build your own plan from your results.</li>
        <li><strong>Try fresh material.</strong> Compare similar attempts to track your progress.</li>
      </ol>
      <p className="profile-summary">{profile.degree} · {profile.department} · Class of {profile.graduation_year}</p>
      <Link to="/profile">Edit profile</Link>
    </dialog>
  </div>
}
