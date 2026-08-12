---
title: "ARCHITECTURE-Security_Guard System-HRIS_Enterprise"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/patrol-ops.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

##### ARCHITECTURE Security Guard System — HRIS + Security Operation + Guard Tour Enterprise

##### 

##### \---

##### 

##### \# 1. Overview

##### 

##### Security Guard System adalah aplikasi enterprise untuk perusahaan security outsourcing yang menggabungkan:

##### 

##### \- HRIS Pegawai

##### \- Absensi Security

##### \- Patroli Operasional

##### \- Guard Tour pengganti device guard tour

##### \- Incident Management

##### \- Evidence Gallery

##### \- AI Smart Analysis

##### \- Arsip Pegawai

##### \- Payroll \& Administrasi

##### \- Employee Self Service

##### 

##### Aplikasi dirancang dengan pendekatan:

##### 

##### \- Mobile first

##### \- Security-first UI

##### \- Scalable per halaman

##### \- Tidak sesak

##### \- Satu halaman fokus satu tujuan utama

##### \- Operasional lapangan sebagai identitas utama sistem

##### \- Absensi menjadi gerbang status ON DUTY

##### \- Guard Tour menjadi fitur premium pengganti device fisik

##### 

##### \---

##### 

##### \# 2. Design Language

##### 

##### \---

##### 

##### \## 2.1 Light Premium Security Theme

##### 

##### Tema utama untuk dashboard pegawai dan employee self service.

##### 

##### Digunakan pada:

##### 

##### \- Dashboard Pegawai

##### \- Absensi

##### \- Foto Selfie

##### \- Perizinan

##### \- Attendance Report

##### \- Arsip Pegawai

##### \- HR \& Administrasi

##### \- Settings

##### 

##### Karakter visual:

##### 

##### \- Cream / warm white

##### \- Gold / coklat emas

##### \- Navy line

##### \- Card glossy

##### \- Rounded card besar

##### \- Shadow lembut

##### \- Layout bersih

##### \- Premium enterprise feel

##### 

##### \---

##### 

##### \## 2.2 Tactical Dark Theme

##### 

##### Tema khusus untuk fitur operasional berat.

##### 

##### Digunakan pada:

##### 

##### \- Guard Tour

##### \- Live Patrol Map

##### \- Checkpoint Scanner

##### \- Patrol Investigative Timeline

##### \- AI Security Intelligence

##### \- AI Investigation Center

##### 

##### Karakter visual:

##### 

##### \- Dark navy

##### \- Neon indicator

##### \- Tactical HUD

##### \- Tactical map

##### \- Glow effect

##### \- Realtime monitoring feel

##### 

##### \---

##### 

##### \# 3. Global Navigation Architecture

##### 

##### \---

##### 

##### \## 3.1 Bottom Navigation Mobile

##### 

##### Menu utama mobile:

##### 

##### 1\. Dashboard

##### 2\. Patrol

##### 3\. Attendance

##### 4\. SOS

##### 5\. More / Settings

##### 

##### Karakter:

##### 

##### \- Bottom fixed navigation

##### \- Navy background

##### \- Gold active indicator

##### \- Center floating shield button

##### \- Large touch target

##### 

##### \---

##### 

##### \## 3.2 Sidebar Dashboard / Tablet

##### 

##### Digunakan untuk layout tablet/web.

##### 

##### Menu:

##### 

##### 1\. Dashboard

##### 2\. Patrol Ops

##### 3\. Guard Tour

##### 4\. Incident

##### 5\. Evidence

##### 6\. Schedule

##### 7\. AI Analysis

##### 8\. Report

##### 9\. Finance

##### 10\. Inbox

##### 11\. Settings

##### 

##### \---

##### 

##### \# 4. Main Employee Dashboard

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Dashboard utama dirancang agar aplikasi terasa sebagai:

##### 

##### ```txt

##### Security Guard System

##### ````

##### 

##### bukan aplikasi presensi biasa.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Header

##### 

##### Komponen:

##### 

##### \* Logo shield

##### \* Nama aplikasi

##### \* Notification

##### \* Foto profil

##### \* Hamburger menu

##### 

##### \---

##### 

##### \## Profile Summary

##### 

##### Komponen:

##### 

##### \* Foto pegawai

##### \* Nama pegawai

##### \* Jabatan

##### \* Site / Pos

##### \* Status ON DUTY / OFF DUTY

##### 

##### \---

##### 

##### \## KPI Card Besar

##### 

##### Grid:

##### 

##### ```txt

##### 2 x 2

##### ```

##### 

##### Komponen:

##### 

##### 1\. Patroli Hari Ini

##### 2\. Jam Dinas

##### 3\. Laporan Kejadian

##### 4\. Kehadiran

##### 

##### \---

##### 

##### \## KPI Card Kecil

##### 

##### Grid:

##### 

##### ```txt

##### 3 kolom x 3 baris

##### ```

##### 

##### Komponen:

##### 

##### 1\. Shift Hari Ini

##### 2\. Checkpoint

##### 3\. Alert Aktif

##### 4\. Teman Dinas Online

##### 5\. SOS Digunakan

##### 6\. Performa Patroli

##### 7\. Insiden Bulan Ini

##### 8\. Dokumentasi

##### 9\. Pelanggaran

##### 

##### \---

##### 

##### \## Fasilitas Utama

##### 

##### Grid:

##### 

##### ```txt

##### 4 kolom x 3 baris

##### ```

##### 

##### Menu:

##### 

##### 1\. Patrol

##### 2\. Attendance

##### 3\. Incident Report

##### 4\. SOS

##### 5\. Duty Notes

##### 6\. Documentation

##### 7\. Announcement

##### 8\. Schedule

##### 9\. Team

##### 10\. Map

##### 11\. History

##### 12\. Settings

##### 

##### \---

##### 

##### \# 5. Attendance Module

##### 

##### \---

##### 

##### \## 5.1 Attendance Page

##### 

##### \# Tujuan

##### 

##### Absensi menjadi gerbang utama status dinas.

##### 

##### Flow utama:

##### 

##### ```txt

##### Belum absen

##### → OFF DUTY

##### → Attendance In

##### → Selfie Validation

##### → GPS Validation

##### → ON DUTY

##### ```

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Header

##### 

##### \* Back button

##### \* Logo shield

##### \* Judul Absensi

##### \* Notification

##### 

##### \---

##### 

##### \## Employee Card

##### 

##### Komponen:

##### 

##### \* Foto pegawai

##### \* Nama

##### \* Jabatan

##### \* Site

##### \* ID Guard

##### 

##### \---

##### 

##### \## Duty Status Card

##### 

##### Komponen:

##### 

##### \* ON DUTY / OFF DUTY

##### \* Shift aktif

##### \* Jam kerja

##### 

##### \---

##### 

##### \## Readiness Indicator

##### 

##### Grid 4 kolom:

##### 

##### 1\. GPS

##### 2\. Internet

##### 3\. Waktu

##### 4\. Battery

##### 

##### Status warna:

##### 

##### \* Hijau

##### \* Kuning

##### \* Merah

##### 

##### \---

##### 

##### \## Shift Information

##### 

##### Komponen:

##### 

##### \* Lokasi absensi

##### \* Radius absensi

##### \* Jam kerja

##### 

##### \---

##### 

##### \## Attendance Action

##### 

##### Grid 2 kolom:

##### 

##### 1\. Attendance In

##### 2\. Attendance Out

##### 

##### \---

##### 

##### \## 5.2 Selfie Validation Page

##### 

##### \# Tujuan

##### 

##### Validasi identitas sebelum attendance.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Camera Preview

##### 

##### Komponen:

##### 

##### \* Face frame

##### \* Face guide

##### \* Lighting indicator

##### 

##### \---

##### 

##### \## Readiness Status

##### 

##### Komponen:

##### 

##### \* GPS ready

##### \* Internet ready

##### \* Time synced

##### \* Device status

##### 

##### \---

##### 

##### \## Capture Action

##### 

##### Komponen:

##### 

##### \* Capture selfie

##### \* Switch camera

##### 

##### \---

##### 

##### \# 6. Leave \& Permission Module

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Pengajuan:

##### 

##### \* izin

##### \* cuti

##### \* izin khusus

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Permission Type

##### 

##### Grid:

##### 

##### 1\. Leave

##### 2\. Permission

##### 

##### \---

##### 

##### \## Permission Form

##### 

##### Komponen:

##### 

##### \* Start date

##### \* End date

##### \* Reason

##### \* Attachment

##### 

##### \---

##### 

##### \## Submit Action

##### 

##### Button:

##### 

##### ```txt

##### Submit Permission

##### ```

##### 

##### \---

##### 

##### \## Permission History

##### 

##### Komponen:

##### 

##### \* Tanggal

##### \* Jenis

##### \* Status

##### \* Durasi

##### 

##### \---

##### 

##### \# 7. Attendance Report Module

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Resume attendance pribadi pegawai.

##### 

##### Fokus:

##### 

##### \* hanya data attendance milik user sendiri

##### \* bukan report seluruh pegawai

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Filter

##### 

##### Komponen:

##### 

##### \* Periode

##### \* Ringkasan/detail

##### 

##### \---

##### 

##### \## KPI Summary

##### 

##### Komponen:

##### 

##### \* Hadir

##### \* Telat

##### \* Tidak hadir

##### \* Jam kerja

##### \* Lembur

##### \* Izin

##### 

##### \---

##### 

##### \## Attendance Chart

##### 

##### Komponen:

##### 

##### \* Grafik kehadiran

##### \* Distribusi attendance

##### 

##### \---

##### 

##### \## Attendance Detail

##### 

##### Table:

##### 

##### \* Check in

##### \* Check out

##### \* Durasi

##### \* Status

##### 

##### \---

##### 

##### \# 8. Patrol Operational Module

##### 

##### Patroli operasional digunakan untuk aktivitas security harian.

##### 

##### \---

##### 

##### \## 8.1 Emergency Command Center

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Pusat emergency operasional.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Panic Button

##### 

##### Komponen:

##### 

##### \* SOS

##### \* Fire

##### \* Medical

##### \* Criminal

##### \* Backup

##### 

##### \---

##### 

##### \## Readiness Status

##### 

##### Komponen:

##### 

##### \* GPS

##### \* Internet

##### \* Radio

##### \* Battery

##### 

##### \---

##### 

##### \## Quick Notes

##### 

##### Komponen:

##### 

##### \* Catatan

##### \* Foto

##### \* Voice note

##### 

##### \---

##### 

##### \## Quick Communication

##### 

##### Komponen:

##### 

##### \* Supervisor

##### \* Team

##### \* Radio

##### \* Chat

##### 

##### \---

##### 

##### \## Active Incident

##### 

##### Komponen:

##### 

##### \* Incident

##### \* Lokasi

##### \* Status

##### \* PIC

##### 

##### \---

##### 

##### \## Activity Timeline

##### 

##### Komponen:

##### 

##### \* Attendance

##### \* Patrol

##### \* Incident

##### \* Notes

##### 

##### \---

##### 

##### \## 8.2 Gate Log \& Visitor

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Digitalisasi gate security.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Vehicle Form

##### 

##### Komponen:

##### 

##### \* Plat nomor

##### \* Jenis kendaraan

##### \* Tujuan

##### \* Driver

##### 

##### \---

##### 

##### \## Vehicle Documentation

##### 

##### Komponen:

##### 

##### \* Foto kendaraan

##### \* Waktu

##### \* Gate position

##### 

##### \---

##### 

##### \## Visitor Activity

##### 

##### Komponen:

##### 

##### \* Masuk

##### \* Keluar

##### \* Pending

##### 

##### \---

##### 

##### \## Summary

##### 

##### KPI:

##### 

##### \* Kendaraan masuk

##### \* Kendaraan keluar

##### \* Visitor

##### 

##### \---

##### 

##### \## 8.3 Handover \& Duty Report

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Digital handover shift.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Shift Information

##### 

##### Komponen:

##### 

##### \* Shift sebelumnya

##### \* Shift berikutnya

##### 

##### \---

##### 

##### \## Area Summary

##### 

##### Komponen:

##### 

##### \* Kondisi area

##### \* Visitor

##### \* Incident pending

##### 

##### \---

##### 

##### \## Handover Notes

##### 

##### Textarea:

##### 

##### \* Catatan shift

##### \* Kendala

##### \* Pending issue

##### 

##### \---

##### 

##### \## Equipment Checklist

##### 

##### Checklist:

##### 

##### \* HT

##### \* Senter

##### \* APAR

##### \* Kunci

##### 

##### \---

##### 

##### \## Documentation

##### 

##### Komponen:

##### 

##### \* Foto

##### \* Video

##### \* Lampiran

##### 

##### \---

##### 

##### \## 8.4 Incident \& Handling

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Laporan incident cepat.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Incident KPI

##### 

##### \* Open

##### \* Progress

##### \* Solved

##### 

##### \---

##### 

##### \## Quick Incident Report

##### 

##### Kategori:

##### 

##### \* Security

##### \* Damage

##### \* Lost item

##### \* Accident

##### 

##### \---

##### 

##### \## Active Incident List

##### 

##### Komponen:

##### 

##### \* Judul

##### \* Lokasi

##### \* Status

##### \* PIC

##### 

##### \---

##### 

##### \## Handling Guide

##### 

##### Step:

##### 

##### 1\. Secure area

##### 2\. Documentation

##### 3\. Escalation

##### 4\. Follow up

##### 

##### \---

##### 

##### \## 8.5 Evidence Gallery

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Pusat dokumentasi evidence.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Evidence Category

##### 

##### \* Photo

##### \* Video

##### \* Audio

##### \* Document

##### 

##### \---

##### 

##### \## Quick Action

##### 

##### \* Camera

##### \* Video

##### \* Audio

##### \* Upload

##### 

##### \---

##### 

##### \## Evidence Gallery

##### 

##### Grid thumbnail.

##### 

##### \---

##### 

##### \## Storage \& Sync

##### 

##### Komponen:

##### 

##### \* Storage usage

##### \* Cloud sync

##### \* Upload status

##### 

##### \---

##### 

##### \# 9. Guard Tour Module

##### 

##### Guard Tour adalah digital patrol tracking system.

##### 

##### \---

##### 

##### \## 9.1 Mission Control

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Pusat guard tour.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Patrol Status

##### 

##### Komponen:

##### 

##### \* ON PATROL

##### \* Timer

##### \* Shift

##### 

##### \---

##### 

##### \## Patrol Progress

##### 

##### Komponen:

##### 

##### \* Checkpoint selesai

##### \* Pending

##### \* Missed

##### 

##### \---

##### 

##### \## Quick Actions

##### 

##### \* Start patrol

##### \* Pause

##### \* Emergency

##### \* Notes

##### 

##### \---

##### 

##### \## Team Activity

##### 

##### Komponen:

##### 

##### \* Patrol member

##### \* Last checkpoint

##### \* Status

##### 

##### \---

##### 

##### \## 9.2 Live Patrol Map

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Realtime tactical patrol map.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Interactive Map

##### 

##### Komponen:

##### 

##### \* Route line

##### \* Guard marker

##### \* Checkpoint

##### \* Incident marker

##### 

##### \---

##### 

##### \## Checkpoint Status

##### 

##### \* Green

##### \* Yellow

##### \* Red

##### \* Blue

##### 

##### \---

##### 

##### \## Floating Action

##### 

##### \* Scan

##### \* Camera

##### \* Voice

##### \* SOS

##### 

##### \---

##### 

##### \# 9.3 Checkpoint Scanner

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Validasi checkpoint patrol.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Scanner Area

##### 

##### Komponen:

##### 

##### \* QR scanner

##### \* NFC

##### \* GPS validation

##### 

##### \---

##### 

##### \## Checkpoint Information

##### 

##### Komponen:

##### 

##### \* Area

##### \* Route

##### \* Priority

##### \* Distance

##### 

##### \---

##### 

##### \## Validation Result

##### 

##### Komponen:

##### 

##### \* GPS accuracy

##### \* Scan valid

##### \* Timestamp

##### 

##### \---

##### 

##### \## Evidence Upload

##### 

##### Komponen:

##### 

##### \* Photo

##### \* Video

##### \* Notes

##### 

##### \---

##### 

##### \## Checklist

##### 

##### \* Area aman

##### \* Lampu aktif

##### \* CCTV normal

##### 

##### \---

##### 

##### \# 9.4 Patrol Investigative Timeline

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Audit trail patroli.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Patrol Header

##### 

##### Komponen:

##### 

##### \* Route

##### \* Guard

##### \* Date

##### \* Status

##### 

##### \---

##### 

##### \## Investigative Timeline

##### 

##### Timeline vertical:

##### 

##### \* Start patrol

##### \* Checkpoint

##### \* Evidence

##### \* Incident

##### \* SOS

##### \* Finish

##### 

##### \---

##### 

##### \## Route Replay

##### 

##### Mini tactical map.

##### 

##### \---

##### 

##### \## Evidence Stream

##### 

##### Komponen:

##### 

##### \* Photo

##### \* Video

##### \* Audio

##### 

##### \---

##### 

##### \## Patrol Analytics

##### 

##### Komponen:

##### 

##### \* Completion

##### \* Idle time

##### \* Response

##### 

##### \---

##### 

##### \# 9.5 Guard Tour Setup

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Setup checkpoint dan route patrol.

##### 

##### Walaupun secara default fitur setup akan disable untuk employee, sistem tetap dirancang agar employee dapat memiliki akses setup apabila diizinkan admin.

##### 

##### Artinya:

##### 

##### ```txt

##### Default:

##### Setup Disabled

##### 

##### Jika di-enable admin:

##### Employee dapat setup route/checkpoint sendiri

##### ```

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Route List

##### 

##### Komponen:

##### 

##### \* Route aktif

##### \* Route nonaktif

##### 

##### \---

##### 

##### \## Route Map

##### 

##### Komponen:

##### 

##### \* Drag checkpoint

##### \* Route line

##### \* Route preview

##### 

##### \---

##### 

##### \## Checkpoint Form

##### 

##### Komponen:

##### 

##### \* Nama titik

##### \* GPS coordinate

##### \* Radius validasi

##### \* Priority

##### \* Photo

##### 

##### \---

##### 

##### \## Patrol Schedule

##### 

##### Komponen:

##### 

##### \* Shift

##### \* Hari

##### \* Random patrol

##### \* Fixed patrol

##### 

##### \---

##### 

##### \## Validation Rules

##### 

##### Toggle:

##### 

##### \* GPS validation

##### \* Fake GPS detection

##### \* Photo required

##### \* Checklist required

##### 

##### \---

##### 

##### \## Setup Permission Status

##### 

##### Komponen:

##### 

##### \* Setup enabled / disabled

##### \* Permission information

##### 

##### \---

##### 

##### \# 10. AI Smart Analysis Module

##### 

##### \---

##### 

##### \## 10.1 AI Security Intelligence

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### AI monitoring realtime gabungan.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## AI KPI

##### 

##### \* Security score

##### \* Threat level

##### \* Patrol coverage

##### \* Incident today

##### 

##### \---

##### 

##### \## AI Heatmap

##### 

##### Komponen:

##### 

##### \* High risk area

##### \* Medium risk

##### \* Safe area

##### 

##### \---

##### 

##### \## Smart Recommendation

##### 

##### Komponen:

##### 

##### \* Additional patrol

##### \* New checkpoint

##### \* Route adjustment

##### 

##### \---

##### 

##### \## Suspicious Detection

##### 

##### Komponen:

##### 

##### \* Idle too long

##### \* Missed checkpoint

##### \* Route anomaly

##### 

##### \---

##### 

##### \## AI Feed

##### 

##### Realtime AI log.

##### 

##### \---

##### 

##### \## Tactical AI Map

##### 

##### Map:

##### 

##### \* Incident

##### \* Guard

##### \* Patrol density

##### \* Hotspot

##### 

##### \---

##### 

##### \## 10.2 AI Investigation \& Analytics

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### AI forensic analysis.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## AI Investigation KPI

##### 

##### \* Compliance

##### \* AI score

##### \* Correlation score

##### 

##### \---

##### 

##### \## AI Patrol Replay

##### 

##### Komponen:

##### 

##### \* Patrol replay

##### \* Route anomaly

##### \* Idle analysis

##### 

##### \---

##### 

##### \## Incident Correlation

##### 

##### Komponen:

##### 

##### \* Incident

##### \* Evidence

##### \* Time correlation

##### 

##### \---

##### 

##### \## AI Evidence Analysis

##### 

##### Komponen:

##### 

##### \* Photo analysis

##### \* Video analysis

##### \* Audio analysis

##### 

##### \---

##### 

##### \## AI Summary

##### 

##### Generated investigation summary.

##### 

##### \---

##### 

##### \# 11. Employee Personal Center

##### 

##### Semua halaman pada Employee Personal Center berfokus pada:

##### 

##### ```txt

##### Data pribadi employee sendiri

##### ```

##### 

##### dan bukan dashboard management seluruh employee.

##### 

##### Fokus utama:

##### 

##### \* input

##### \* upload

##### \* update pribadi

##### \* self service

##### \* personal archive

##### 

##### bukan:

##### 

##### \* report massal

##### \* monitoring employee lain

##### 

##### \---

##### 

##### \## 11.1 Profile \& Archive Center

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Pusat arsip pribadi employee.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Profile Identity

##### 

##### Komponen:

##### 

##### \* Foto profil

##### \* Nama

##### \* Jabatan

##### \* Site

##### \* Email

##### \* Nomor HP

##### 

##### \---

##### 

##### \## Archive Upload

##### 

##### Komponen:

##### 

##### \* Upload KTP

##### \* Upload KK

##### \* Upload NPWP

##### \* Upload BPJS

##### \* Upload Sertifikat

##### \* Upload Kontrak

##### \* Upload Foto formal

##### 

##### \---

##### 

##### \## Document Status

##### 

##### Status:

##### 

##### \* Verified

##### \* Pending

##### \* Rejected

##### \* Expired

##### 

##### \---

##### 

##### \## Archive Timeline

##### 

##### Komponen:

##### 

##### \* Upload history

##### \* Validation history

##### 

##### \---

##### 

##### \## Storage Summary

##### 

##### Komponen:

##### 

##### \* Storage usage

##### \* Sync status

##### 

##### \---

##### 

##### \## 11.2 HR \& Administrative Service

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Self service HR employee.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Payroll

##### 

##### Komponen:

##### 

##### \* Slip gaji pribadi

##### \* Histori gaji pribadi

##### \* BPJS pribadi

##### \* Pajak pribadi

##### 

##### \---

##### 

##### \## Administrative Request

##### 

##### Komponen:

##### 

##### \* Request ubah data

##### \* Request izin

##### \* Request update rekening

##### 

##### \---

##### 

##### \## Communication Center

##### 

##### Komponen:

##### 

##### \* Pesan HR

##### \* Pesan supervisor

##### \* Notifikasi administrasi

##### 

##### \---

##### 

##### \## Personal Employment Information

##### 

##### Komponen:

##### 

##### \* Status kerja

##### \* Site

##### \* Histori penempatan pribadi

##### 

##### \---

##### 

##### \## Personal Equipment

##### 

##### Komponen:

##### 

##### \* HT

##### \* Seragam

##### \* Kartu akses

##### \* Rompi

##### \* Senter

##### 

##### \---

##### 

##### \## 11.3 App Settings \& Security

##### 

##### \---

##### 

##### \# Tujuan

##### 

##### Pengaturan aplikasi dan keamanan personal.

##### 

##### \---

##### 

##### \# Layout

##### 

##### \---

##### 

##### \## Account Security

##### 

##### Komponen:

##### 

##### \* Change password

##### \* Fingerprint

##### \* Face unlock

##### 

##### \---

##### 

##### \## Device Management

##### 

##### Komponen:

##### 

##### \* Device aktif

##### \* Last login

##### \* Logout all device

##### 

##### \---

##### 

##### \## Appearance

##### 

##### Komponen:

##### 

##### \* Theme

##### \* Font size

##### \* Density

##### \* Language

##### 

##### \---

##### 

##### \## Notification

##### 

##### Komponen:

##### 

##### \* Patrol notification

##### \* Incident alert

##### \* SOS alert

##### \* Payroll alert

##### 

##### \---

##### 

##### \## Device Health

##### 

##### Komponen:

##### 

##### \* GPS

##### \* Camera

##### \* Storage

##### \* Battery

##### \* Sync

##### 

##### \---

##### 

##### \## Patrol Preference

##### 

##### Komponen:

##### 

##### \* Battery saving

##### \* Fake GPS detection

##### \* Auto capture evidence

##### 

##### \---

##### 

##### \## Help \& Support

##### 

##### Komponen:

##### 

##### \* SOP

##### \* FAQ

##### \* Tutorial

##### \* Support

##### 

##### \---

##### 

##### \## App Information

##### 

##### Komponen:

##### 

##### \* Version

##### \* Build

##### \* Update

##### 

##### \---

##### 

##### \## Logout

##### 

##### Button:

##### 

##### ```txt

##### LOGOUT

##### ```

##### 

##### \---

##### 

##### \# 12. Backend Domain Architecture

##### 

##### \---

##### 

##### \## Auth Service

##### 

##### Mengelola:

##### 

##### \* Login

##### \* Session

##### \* Device binding

##### \* Biometric auth

##### 

##### \---

##### 

##### \## Employee Service

##### 

##### Mengelola:

##### 

##### \* Data employee

##### \* Site

##### \* Department

##### \* Employee profile

##### 

##### \---

##### 

##### \## Attendance Service

##### 

##### Mengelola:

##### 

##### \* Attendance

##### \* Selfie validation

##### \* GPS validation

##### \* Shift validation

##### 

##### \---

##### 

##### \## Patrol Operational Service

##### 

##### Mengelola:

##### 

##### \* Emergency

##### \* Gate log

##### \* Incident

##### \* Handover

##### \* Evidence

##### 

##### \---

##### 

##### \## Guard Tour Service

##### 

##### Mengelola:

##### 

##### \* Route

##### \* Checkpoint

##### \* Patrol session

##### \* Scan validation

##### \* Timeline

##### 

##### \---

##### 

##### \## Evidence Service

##### 

##### Mengelola:

##### 

##### \* Photo

##### \* Video

##### \* Audio

##### \* Document

##### 

##### \---

##### 

##### \## Archive Service

##### 

##### Mengelola:

##### 

##### \* KTP

##### \* KK

##### \* NPWP

##### \* BPJS

##### \* Sertifikat

##### \* Kontrak

##### 

##### \---

##### 

##### \## HR Service

##### 

##### Mengelola:

##### 

##### \* Payroll

##### \* Request employee

##### \* Communication

##### 

##### \---

##### 

##### \## AI Analysis Service

##### 

##### Mengelola:

##### 

##### \* Risk analysis

##### \* Heatmap

##### \* Recommendation

##### \* Investigation summary

##### 

##### \---

##### 

##### \## Notification Service

##### 

##### Mengelola:

##### 

##### \* Push notification

##### \* SOS alert

##### \* Attendance alert

##### \* Patrol alert

##### 

##### \---

##### 

##### \# 13. Main Data Flow

##### 

##### \---

##### 

##### \## Attendance Flow

##### 

##### ```txt

##### Attendance In

##### → Selfie Validation

##### → GPS Validation

##### → Attendance Saved

##### → Status ON DUTY

##### ```

##### 

##### \---

##### 

##### \## Guard Tour Flow

##### 

##### ```txt

##### Start Patrol

##### → Route Active

##### → Scan Checkpoint

##### → Upload Evidence

##### → Save Timeline

##### → Patrol Completed

##### ```

##### 

##### \---

##### 

##### \## Incident Flow

##### 

##### ```txt

##### Create Incident

##### → Add Evidence

##### → Save Incident

##### → Timeline Update

##### → AI Correlation

##### ```

##### 

##### \---

##### 

##### \## Employee Archive Flow

##### 

##### ```txt

##### Upload Document

##### → Validation

##### → Pending Review

##### → Approved / Rejected

##### → Archive Timeline Updated

##### ```

##### 

##### \---

##### 

##### \# 14. Conclusion

##### 

##### Sistem ini membentuk:

##### 

##### ```txt

##### Security Workforce Enterprise Platform

##### ```

##### 

##### yang menggabungkan:

##### 

##### \* HRIS

##### \* Attendance

##### \* Patrol Operational

##### \* Guard Tour

##### \* Incident

##### \* Evidence

##### \* Employee Archive

##### \* Payroll

##### \* AI Analysis

##### \* Employee Self Service

##### 

##### dengan pendekatan:

##### 

##### \* mobile-first

##### \* scalable

##### \* security-focused

##### \* operational-ready

##### \* enterprise-ready

##### 

##### ```

##### ```

##### 

