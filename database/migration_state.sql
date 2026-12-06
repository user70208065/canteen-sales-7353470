--
-- PostgreSQL database dump
--

\restrict jj9QXF6FtIymbRxNGebkaseFhQoaNikvRfmVYvXsjgmAYJTnsslef3UDNYDyw0c

-- Dumped from database version 16.10
-- Dumped by pg_dump version 16.10

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Data for Name: django_migrations; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.django_migrations (id, app, name, applied) VALUES (1, 'contenttypes', '0001_initial', '2026-12-06 19:07:15.992783+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (2, 'auth', '0001_initial', '2026-12-06 19:07:16.075975+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (3, 'admin', '0001_initial', '2026-12-06 19:07:16.095905+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (4, 'admin', '0002_logentry_remove_auto_add', '2026-12-06 19:07:16.101925+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (5, 'admin', '0003_logentry_add_action_flag_choices', '2026-12-06 19:07:16.10848+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (6, 'contenttypes', '0002_remove_content_type_name', '2026-12-06 19:07:16.118999+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (7, 'auth', '0002_alter_permission_name_max_length', '2026-12-06 19:07:16.124547+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (8, 'auth', '0003_alter_user_email_max_length', '2026-12-06 19:07:16.130057+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (9, 'auth', '0004_alter_user_username_opts', '2026-12-06 19:07:16.134056+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (10, 'auth', '0005_alter_user_last_login_null', '2026-12-06 19:07:16.140075+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (11, 'auth', '0006_require_contenttypes_0002', '2026-12-06 19:07:16.140075+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (12, 'auth', '0007_alter_validators_add_error_messages', '2026-12-06 19:07:16.146082+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (13, 'auth', '0008_alter_user_username_max_length', '2026-12-06 19:07:16.16212+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (14, 'auth', '0009_alter_user_last_name_max_length', '2026-12-06 19:07:16.16963+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (15, 'auth', '0010_alter_group_name_max_length', '2026-12-06 19:07:16.175381+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (16, 'auth', '0011_update_proxy_permissions', '2026-12-06 19:07:16.179893+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (17, 'auth', '0012_alter_user_first_name_max_length', '2026-12-06 19:07:16.185897+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (18, 'sales', '0001_initial', '2026-12-06 19:07:16.237093+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (19, 'sales', '0002_sale_request_id', '2026-12-06 19:07:16.244017+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (20, 'sales', '0003_sale_cashier', '2026-12-06 19:07:16.255551+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (21, 'sales', '0004_staff_profile', '2026-12-06 19:07:16.271652+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (22, 'sales', '0005_stock_balance', '2026-12-06 19:07:16.291709+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (23, 'sales', '0006_stock_movement', '2026-12-06 19:07:16.314775+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (24, 'sales', '0007_track_sale_stock', '2026-12-06 19:07:16.37795+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (25, 'sales', '0008_feedback', '2026-12-06 19:07:16.39149+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (26, 'sales', '0009_feedback_status', '2026-12-06 19:07:16.39449+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (27, 'sales', '0010_canteen_settings', '2026-12-06 19:07:16.399489+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (28, 'sales', '0011_document', '2026-12-06 19:07:16.420947+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (29, 'sales', '0012_document_permissions', '2026-12-06 19:07:16.42748+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (30, 'sales', '0013_canteen_working_hours', '2026-12-06 19:07:16.429985+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (31, 'sales', '0014_canteen_contact_email', '2026-12-06 19:07:16.434992+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (32, 'sales', '0015_document_database_storage', '2026-12-06 19:07:16.448521+03');
INSERT INTO public.django_migrations (id, app, name, applied) VALUES (33, 'sessions', '0001_initial', '2026-12-06 19:07:16.460582+03');


--
-- Name: django_migrations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.django_migrations_id_seq', 33, true);


--
-- PostgreSQL database dump complete
--

\unrestrict jj9QXF6FtIymbRxNGebkaseFhQoaNikvRfmVYvXsjgmAYJTnsslef3UDNYDyw0c
