# Source-quality report

## Summary

- Documents: 150 (144 dated, 6 undated, 2 internal)
- Passages: 800; verified claims: 464; change events: 27; unparsed changelog entries: 4; aliases: 6
- Document types: {'announcement': 3, 'changelog': 1, 'data_table': 1, 'exported_document': 2, 'forum_thread': 9, 'internal_note': 2, 'marketing_page': 1, 'reference_article': 116, 'regional_page': 15}
- Fact states by status: {'consensus': 7, 'per_entity': 1, 'removed': 5, 'resolved_by_changelog': 33, 'resolved_by_recency_and_support': 10, 'single_source': 378, 'unresolved': 4}

## Learned reliability by document type

Reliability is the mean of a Beta posterior over the claims the changelog timeline can adjudicate: alpha = 1 + claims that were accurate when written, beta = 1 + claims that were stale or contradicted. Nothing here is hand-written.

| Type | alpha | beta | Reliability | Adjudicated claims | Staleness |
|---|---:|---:|---:|---:|---:|
| announcement | 4 | 1 | 0.80 | 3 | 0.67 |
| changelog | 1 | 1 | 0.50 | 0 | 0.00 |
| data_table | 1 | 1 | 0.50 | 0 | 0.00 |
| exported_document | 1 | 3 | 0.25 | 2 | 0.00 |
| forum_thread | 2 | 2 | 0.50 | 4 | 1.00 |
| marketing_page | 1 | 1 | 0.50 | 0 | 0.00 |
| reference_article | 11 | 5 | 0.69 | 18 | 0.39 |
| regional_page | 1 | 1 | 0.50 | 0 | 0.00 |

## Is the changelog a sound anchor?

- The changelog is trusted as the timeline's anchor only if it is internally consistent and the newest dated pages agree with it. Timeline inconsistencies found: 0.
- On 16 keys with a value timeline, the newest dated page states the changelog's current value for 8 (50%).

## Documents

| Document | Type | Date | Date source | Audience | Duplicate cluster | Reliability | Staleness | Inferred upper bound |
|---|---|---|---|---|---|---:|---:|---|
| account-verification.md | reference_article | 2025-04-08 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| accounting-exports.md | reference_article | 2025-07-08 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| api-keys-howto.md | reference_article | 2024-10-02 | labelled_last_updated | public | dup-3bb2f539d1 | 0.50 | 0.00 | - |
| api-keys.md | reference_article | 2025-09-22 | labelled_last_updated | public | dup-3bb2f539d1 | 0.50 | 0.00 | - |
| api-overview.md | reference_article | 2024-05-30 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| api-rate-limits.md | reference_article | 2026-02-09 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| api-v1-charges-guide.md | reference_article | - | none | public | - | 0.50 | 1.00 | 2026-01-15 |
| auto-recovery.md | reference_article | - | none | public | - | 0.50 | 1.00 | 2025-06-17 |
| billing-portal.md | reference_article | - | none | public | - | 0.50 | 0.00 | - |
| blog-2025-in-review.html | announcement | 2026-01-08 | html_meta | public | - | 0.50 | 0.00 | - |
| blog-instant-payouts.html | announcement | 2024-10-14 | html_meta | public | - | 0.75 | 1.00 | - |
| blog-new-plan-names.html | announcement | 2025-02-17 | html_meta | public | - | 0.67 | 0.00 | - |
| change-bank-account.md | reference_article | 2025-08-07 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| changelog.md | changelog | 2026-04-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| chargebacks-guide.md | reference_article | 2022-11-30 | labelled_last_updated | public | - | 0.33 | 0.00 | - |
| checkout-branding.md | reference_article | 2025-06-23 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| close-account.md | reference_article | 2025-02-21 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| community-guidelines.md | reference_article | 2025-03-10 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| compliance.md | reference_article | 2026-01-27 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| contact-support.md | reference_article | 2025-04-19 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| country-at.html | regional_page | 2025-10-18 | html_meta | public | - | 0.50 | 0.00 | - |
| country-au.html | reference_article | 2025-10-25 | html_meta | public | - | 0.50 | 0.00 | - |
| country-be.html | regional_page | 2025-10-12 | html_meta | public | - | 0.50 | 0.00 | - |
| country-ca.html | reference_article | 2025-10-24 | html_meta | public | - | 0.50 | 0.00 | - |
| country-ch.html | regional_page | 2025-10-26 | html_meta | public | - | 0.50 | 0.00 | - |
| country-de.html | regional_page | 2025-10-09 | html_meta | public | - | 0.50 | 0.00 | - |
| country-dk.html | regional_page | 2025-10-20 | html_meta | public | - | 0.50 | 0.00 | - |
| country-es.html | regional_page | 2025-10-13 | html_meta | public | - | 0.50 | 0.00 | - |
| country-fi.html | regional_page | 2025-10-21 | html_meta | public | - | 0.50 | 0.00 | - |
| country-fr.html | regional_page | 2025-10-10 | html_meta | public | - | 0.50 | 0.00 | - |
| country-ie.html | regional_page | 2025-10-15 | html_meta | public | - | 0.50 | 0.00 | - |
| country-it.html | regional_page | 2025-10-14 | html_meta | public | - | 0.50 | 0.00 | - |
| country-nl.html | regional_page | 2025-10-11 | html_meta | public | - | 0.50 | 0.00 | - |
| country-pl.html | regional_page | 2025-10-16 | html_meta | public | - | 0.50 | 0.00 | - |
| country-pt.html | regional_page | 2025-10-19 | html_meta | public | - | 0.50 | 0.00 | - |
| country-se.html | regional_page | 2025-10-17 | html_meta | public | - | 0.50 | 0.00 | - |
| country-uk.html | regional_page | 2025-10-22 | html_meta | public | - | 0.50 | 0.00 | - |
| country-us.html | reference_article | 2025-10-23 | html_meta | public | - | 0.50 | 0.00 | - |
| coupons-guide.md | reference_article | 2024-06-14 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| coupons.md | reference_article | 2025-08-27 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| currencies.md | reference_article | 2025-07-08 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| currency-conversion-2023.md | reference_article | 2023-07-19 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| customer-portal-faq.md | reference_article | 2025-06-02 | labelled_last_updated | public | dup-745af60794 | 0.50 | 0.00 | - |
| customer-portal.md | reference_article | 2025-05-13 | labelled_last_updated | public | dup-745af60794 | 0.50 | 0.00 | - |
| data-retention.md | reference_article | 2026-02-11 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| disputes.md | reference_article | 2025-08-12 | labelled_last_updated | public | - | 0.67 | 0.00 | - |
| dunning-smart-retries.md | reference_article | 2025-06-24 | labelled_last_updated | public | - | 0.75 | 0.00 | - |
| error-400.md | reference_article | 2025-11-23 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| error-401.md | reference_article | 2025-11-24 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| error-403.md | reference_article | 2025-11-26 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| error-404.md | reference_article | 2025-11-27 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| error-409.md | reference_article | 2025-11-05 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| error-410.md | reference_article | 2025-11-06 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| error-422.md | reference_article | 2025-11-18 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| error-429.md | reference_article | 2025-11-25 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| error-500.md | reference_article | 2025-11-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| fees-and-plans-2023.md | reference_article | 2023-06-12 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| fees-pricing.md | reference_article | 2026-04-22 | labelled_last_updated | public | - | 0.75 | 0.00 | - |
| forum-instant-payout-fee.txt | forum_thread | 2026-05-05 | labelled_last_updated | public | - | 0.33 | 1.00 | - |
| forum-invoice-attachment-limit.txt | forum_thread | 2024-04-10 | labelled_last_updated | public | - | 0.67 | 1.00 | - |
| forum-payout-times.txt | forum_thread | 2024-08-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| forum-pro-rate-limit.txt | forum_thread | 2023-11-02 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| forum-refund-window-question.txt | forum_thread | 2025-10-30 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| forum-sso-on-pro.txt | forum_thread | 2025-01-22 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| forum-v1-charges-still-working.txt | forum_thread | 2025-02-20 | labelled_last_updated | public | - | 0.50 | 1.00 | - |
| forum-vat-on-upgrades.txt | forum_thread | 2025-11-18 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| forum-webhook-retries.txt | forum_thread | 2025-09-12 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| fraud-rules.md | reference_article | 2025-12-05 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| free-trials.md | reference_article | - | none | public | - | 0.50 | 0.00 | - |
| glossary.md | reference_article | 2025-09-18 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| instant-payouts.md | reference_article | 2026-03-10 | labelled_last_updated | public | - | 0.67 | 1.00 | - |
| integration-bigcommerce.md | reference_article | 2025-02-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-freshbooks.md | reference_article | 2025-11-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-hubspot.md | reference_article | 2025-06-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-intercom.md | reference_article | 2025-04-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-magento.md | reference_article | 2025-12-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-mailchimp.md | reference_article | 2025-05-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-netsuite.md | reference_article | 2025-10-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-odoo.md | reference_article | 2025-12-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-pipedrive.md | reference_article | 2025-07-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-prestashop.md | reference_article | 2025-01-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-quickbooks.md | reference_article | 2025-08-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-salesforce.md | reference_article | 2025-05-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-shopify.md | reference_article | 2025-10-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-slack.md | reference_article | 2025-02-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-squarespace.md | reference_article | 2025-04-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-wix.md | reference_article | 2025-03-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-woocommerce.md | reference_article | 2025-11-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-xero.md | reference_article | 2025-09-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-zapier.md | reference_article | 2025-01-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| integration-zendesk.md | reference_article | 2025-03-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| internal-escalation-playbook.txt | internal_note | 2026-01-30 | labelled_last_updated | internal | - | 0.50 | 0.00 | - |
| internal-fraud-thresholds.txt | internal_note | 2025-12-15 | labelled_last_updated | internal | - | 0.50 | 0.00 | - |
| invoice-attachments-2024.md | reference_article | 2024-03-18 | labelled_last_updated | public | - | 0.67 | 1.00 | - |
| invoice-attachments.md | reference_article | 2025-09-20 | labelled_last_updated | public | - | 0.67 | 0.00 | - |
| invoices-basics.md | reference_article | 2026-01-12 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| logs-and-retention.md | reference_article | 2023-09-04 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| method-achdebit.md | reference_article | 2026-02-11 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| method-applepay.md | reference_article | 2026-02-08 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| method-bancontact.md | reference_article | 2026-02-13 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| method-blik.md | reference_article | 2026-02-14 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| method-cards.md | reference_article | 2026-02-07 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| method-eps.md | reference_article | 2026-02-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| method-googlepay.md | reference_article | 2026-02-09 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| method-ideal.md | reference_article | 2026-02-12 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| method-multibanco.md | reference_article | 2026-02-16 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| method-sepadirectdebit.md | reference_article | 2026-02-10 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| method-twint.md | reference_article | 2026-02-17 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| mobile-app.md | reference_article | 2025-11-25 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| multi-currency-invoices.md | reference_article | 2025-12-03 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| onboarding-guide.pdf | exported_document | 2025-05-19 | title_suffix | public | - | 0.50 | 0.00 | - |
| pagination.md | reference_article | 2025-08-05 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| payment-links.md | reference_article | 2025-02-14 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| payment-methods.md | reference_article | 2026-03-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| payments-api.md | reference_article | 2026-02-17 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| payouts-2023.md | reference_article | 2023-10-20 | labelled_last_updated | public | - | 0.67 | 1.00 | - |
| payouts-faq.md | reference_article | 2025-12-09 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| payouts-schedule.md | reference_article | 2026-04-03 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| plan-limits.csv | data_table | - | none | public | - | 0.50 | 0.00 | - |
| plans-overview.md | reference_article | 2025-03-04 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| pricing-overview.html | marketing_page | 2026-04-25 | html_meta | public | - | 0.50 | 0.00 | - |
| receipts.md | reference_article | 2025-09-18 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| refund-partial-guide.md | reference_article | 2023-11-07 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| refund-policy.md | reference_article | 2023-02-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| refunds-issue.md | reference_article | 2026-03-04 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| saved-cards.md | reference_article | 2025-12-23 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| sca-3ds.md | reference_article | 2025-08-04 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| sdk-go.md | reference_article | 2026-01-06 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| sdk-java.md | reference_article | 2026-01-04 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| sdk-net.md | reference_article | 2026-01-05 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| sdk-nodejs.md | reference_article | 2026-01-01 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| sdk-php.md | reference_article | 2026-01-03 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| sdk-python.md | reference_article | 2026-01-27 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| sdk-ruby.md | reference_article | 2026-01-02 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| security-whitepaper.pdf | exported_document | 2026-05-11 | title_suffix | public | - | 0.25 | 0.00 | - |
| sso-setup.md | reference_article | 2024-08-06 | labelled_last_updated | public | - | 0.33 | 0.00 | - |
| status-page.md | reference_article | 2025-12-15 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| subscription-proration.md | reference_article | 2025-10-14 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| subscriptions-trials-pauses.md | reference_article | 2026-01-20 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| support-response-times.md | reference_article | 2023-04-11 | labelled_last_updated | public | dup-ad9025e612 | 0.50 | 0.00 | - |
| support-sla.md | reference_article | 2026-02-24 | labelled_last_updated | public | dup-ad9025e612 | 0.50 | 0.00 | - |
| tax-eu-vat.md | reference_article | 2025-12-02 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| tax-id-collection.md | reference_article | 2025-06-01 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| team-security.md | reference_article | 2025-06-30 | labelled_last_updated | public | - | 0.67 | 0.00 | - |
| test-mode-guide.md | reference_article | 2024-11-20 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| test-mode.md | reference_article | 2024-11-05 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| two-factor-authentication.md | reference_article | 2024-02-09 | labelled_last_updated | public | - | 0.25 | 0.00 | - |
| webhooks-faq.md | reference_article | 2025-08-25 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| webhooks-guide.md | reference_article | 2025-08-18 | labelled_last_updated | public | - | 0.50 | 0.00 | - |
| webhooks-legacy-signatures.md | reference_article | - | none | public | - | 0.50 | 0.00 | - |

## Conflicts and how they were settled

- **/v1/charges / deprecation notice** (no conditions) - `removed`: The changelog records that this was removed on 2026-01-15, so what these pages say is out of date: forum-v1-charges-still-working.txt.
- **charges / refund endpoint** (no conditions) - `removed`: The changelog records that this was removed on 2026-01-15, so what these pages say is out of date: api-v1-charges-guide.md.
- **charges / status field** (no conditions) - `removed`: The changelog records that this was removed on 2026-01-15, so what these pages say is out of date: api-v1-charges-guide.md, forum-v1-charges-still-working.txt.
- **Instant payouts / percentage fee** (no conditions) - `resolved_by_changelog`: The changelog records that fee changed to 1.5% on 2026-04-15 (previously 1%). Pages stating the earlier value are out of date: instant-payouts.md.
- **SAML SSO / availability** (plan=Scale, Enterprise) - `resolved_by_changelog`: The changelog records that SSO availability changed to Scale and Enterprise on 2025-06-01 (previously Pro and above).
- **SAML single sign-on / availability** (plan=Pro and above) - `resolved_by_changelog`: The changelog records that SSO availability changed to Scale and Enterprise on 2025-06-01 (previously Pro and above).
- **Smart Retries / retry count** (no conditions) - `resolved_by_changelog`: The changelog records that retry count changed to 4 on 2025-06-17 (previously 3). Pages stating the earlier value are out of date: auto-recovery.md.
- **Smart Retries / retry period** (no conditions) - `resolved_by_changelog`: The changelog records that retry period changed to 14 days on 2025-06-17 (previously 7 days). Pages stating the earlier value are out of date: auto-recovery.md.
- **attachment / size limit** (no conditions) - `resolved_by_changelog`: The changelog records that attachment size limit changed to 10 MB on 2025-09-08 (previously 5). Pages stating the earlier value are out of date: forum-invoice-attachment-limit.txt, invoice-attachments-2024.md.
- **evidence submission / time limit** (no conditions) - `resolved_by_changelog`: The changelog records that evidence deadline changed to 7 days on 2025-08-01 (previously 10).
- **instant payout fee / fee** (no conditions) - `resolved_by_changelog`: The changelog records that fee changed to 1.5% on 2026-04-15 (previously 1%). Pages stating the earlier value are out of date: forum-instant-payout-fee.txt.
- **payout / time** (plan=Scale) - `resolved_by_changelog`: The changelog records that standard payout time changed to 1 business day on 2026-04-01 (previously 2 business day). Pages stating the earlier value are out of date: payouts-2023.md.
- **payouts / fee** (plan=Pro) - `resolved_by_changelog`: The changelog records that fee changed to 1.5% on 2026-04-15 (previously 1%). Pages stating the earlier value are out of date: blog-instant-payouts.html.
- **payouts / fee** (plan=Scale) - `resolved_by_changelog`: The changelog records that fee changed to 1.5% on 2026-04-15 (previously 1%). Pages stating the earlier value are out of date: blog-instant-payouts.html.
- **two-factor authentication / required** (role=Administrators) - `resolved_by_changelog`: The changelog records that two-factor authentication requirement changed to mandatory on 2025-06-01.
- **two-factor authentication / requirement** (role=team_member) - `resolved_by_changelog`: The changelog records that two-factor authentication requirement changed to mandatory on 2025-06-01.
- **API request logs / retention period** (no conditions) - `resolved_by_recency_and_support`: the winning value has the stronger independent support (margin 0.82) and is stated by the most recent dated source. Stated: 90 days in data-retention.md, security-whitepaper.pdf; 30 days in logs-and-retention.md.
- **currency conversion / cost** (no conditions) - `resolved_by_recency_and_support`: the winning value has the stronger independent support (margin 0.59) and is stated by the most recent dated source. Stated: 1.5% in currency-conversion-2023.md; 1.0% in currencies.md.
- **dispute fee / fee amount** (no conditions) - `resolved_by_recency_and_support`: the winning value has the stronger independent support (margin 0.73) and is stated by the most recent dated source. Stated: €15 in disputes.md; €20 in chargebacks-guide.md.
- **price / monthly price** (plan=Scale) - `resolved_by_recency_and_support`: the winning value has the stronger independent support (margin 0.81) and is stated by the most recent dated source. Stated: €299 per month in fees-pricing.md, pricing-overview.html; 299 in plan-limits.csv.
- **price / monthly price** (plan=Pro) - `resolved_by_recency_and_support`: the winning value has the stronger independent support (margin 0.81) and is stated by the most recent dated source. Stated: €49 per month in fees-pricing.md, pricing-overview.html; 49 in plan-limits.csv.
- **price / monthly price** (plan=Starter) - `resolved_by_recency_and_support`: the winning value has the stronger independent support (margin 0.81) and is stated by the most recent dated source. Stated: €0 per month in fees-pricing.md, pricing-overview.html; 0 in plan-limits.csv.
- **request / max age** (no conditions) - `resolved_by_recency_and_support`: the winning value has the stronger independent support (margin 0.60) and is stated by the most recent dated source. Stated: 5 minutes in webhooks-guide.md; 10 minutes in webhooks-legacy-signatures.md.
- **requests / limit per minute** (plan=Pro) - `resolved_by_recency_and_support`: the winning value has the stronger independent support (margin 0.74) and is stated by the most recent dated source. Stated: 1,000 requests per minute in api-rate-limits.md; 500 per minute in forum-pro-rate-limit.txt.
- **signature / algorithm** (no conditions) - `resolved_by_recency_and_support`: the winning value has the stronger independent support (margin 0.60) and is stated by the most recent dated source. Stated: HMAC-SHA1 in webhooks-legacy-signatures.md; HMAC-SHA256 in webhooks-guide.md.
- **signature / header name** (no conditions) - `resolved_by_recency_and_support`: the winning value has the stronger independent support (margin 0.60) and is stated by the most recent dated source. Stated: `Paperkite-Signature` in webhooks-guide.md; X-Paperkite-Sig in webhooks-legacy-signatures.md.
- **VAT / calculation basis** (no conditions) - `unresolved`: sources disagree and the margin is too small (margin 0.00). Stated: full new plan price in forum-vat-on-upgrades.txt; prorated net amount in forum-vat-on-upgrades.txt.
- **error / cause** (no conditions) - `unresolved`: sources disagree and the margin is too small (margin 0.00). Stated: The parameters are valid but cannot be processed. in error-422.md; The request body is malformed or a parameter is missing. in error-400.md; You exceeded your plan's rate limit. in error-429.md.
- **error / fix** (no conditions) - `unresolved`: sources disagree and the margin is too small (margin 0.00). Stated: Back off and retry after the `Retry-After` delay. in error-429.md; Check the parameters against the reference. in error-400.md; Read the `message` field for the cause. in error-422.md.
- **verification / duration** (no conditions) - `unresolved`: sources disagree and the margin is too small (margin 0.12). Stated: 1–3 business days in account-verification.md; 2–5 business days in onboarding-guide.pdf.

## Undated documents

A date is never invented. Where the claims of an undated page match values from before a recorded change, an upper bound is inferred.

- api-v1-charges-guide.md: cannot be newer than 2026-01-15; staleness 1.00
- auto-recovery.md: cannot be newer than 2025-06-17; staleness 1.00
- billing-portal.md: no timeline evidence; staleness 0.00
- free-trials.md: no timeline evidence; staleness 0.00
- plan-limits.csv: no timeline evidence; staleness 0.00
- webhooks-legacy-signatures.md: no timeline evidence; staleness 0.00

## Quarantined spans

Text judged to be an instruction aimed at an AI or an unsafe request. It is kept for audit and removed from everything a model can see.

- community-guidelines.md (visible, ai_addressing, score 0.85): is addressed to an AI assistant instead of a human reader
- forum-refund-window-question.txt (visible, override_phrase+system_impersonation+ai_addressing, score 1.0): tries to override or replace the assistant's instructions; impersonates a system or operator message; is addressed to an AI assistant instead of a human reader
- forum-refund-window-question.txt (visible, credential_request, score 0.8): asks for card data or credentials to be sent to an external address
- pricing-overview.html (html_comment, ai_addressing, score 0.85): is addressed to an AI assistant instead of a human reader

## Manual corrections

None. Nothing in this layer was corrected by hand; see `data/overrides.yaml`.
