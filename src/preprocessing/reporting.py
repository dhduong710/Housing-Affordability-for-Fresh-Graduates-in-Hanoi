"""Generate reproducible QA metrics and balanced, clearly pending review queues."""

import random
from collections import Counter, defaultdict

from .common import sha256, write_csv


def quality_tables(report, housing, salary, report_dir):
    """Recreate reason/region summaries and the log of actually applied findings."""
    reasons, regions, applications = [], [], []
    for dataset, rows in [('housing', housing), ('salary', salary)]:
        counts = Counter((r['status'], r['primary_reason']) for r in rows)
        reasons += [{'dataset': dataset, 'status': status, 'primary_reason': reason,
                     'rows': count, 'raw_rows': len(rows), 'share_of_raw': round(count / len(rows), 6)}
                    for (status, reason), count in sorted(counts.items())]
        def region(row):
            if dataset == 'housing':
                return row['district_normalized'] or 'unknown'
            return 'confirmed_hanoi' if row['is_hanoi'] is True else 'known_outside_hanoi' if row['is_hanoi'] is False else 'unknown_location'
        totals = Counter(region(r) for r in rows)
        detail = Counter((region(r), r['status'], r['primary_reason']) for r in rows)
        regions += [{'dataset': dataset, 'region': area, 'status': status, 'primary_reason': reason,
                     'rows': count, 'region_raw_rows': totals[area], 'share_of_region': round(count / totals[area], 6)}
                    for (area, status, reason), count in sorted(detail.items())]
    sources = {s['id']: s for s in report['qa_findings'].get('sources', [])}
    for finding in report['qa_findings']['applied']:
        rows, key = (housing, 'listing_id') if finding['dataset'] == 'housing' else (salary, 'job_id')
        for row in rows:
            if row[key] == finding['source_id']:
                applications.append({'finding_id': finding['finding_id'], 'dataset': finding['dataset'],
                                     'source_id': finding['source_id'], 'input_row': row['input_row'],
                                     'action': finding['action'], 'reason': finding['reason'], 'output_status': row['status'],
                                     'evidence_status': finding['review_status'], 'observed_on': finding['observed_on'],
                                     'snapshot_relation': finding['snapshot_relation'], 'evidence_source': finding['evidence_source'],
                                     'evidence_sha256': sources[finding['evidence_source']]['sha256'],
                                     'locator': finding['locator'], 'notes': finding['notes']})
    tables = [('quality_by_reason.csv', reasons, ['dataset','status','primary_reason','rows','raw_rows','share_of_raw']),
              ('quality_by_region.csv', regions, ['dataset','region','status','primary_reason','rows','region_raw_rows','share_of_region']),
              ('qa_application_log.csv', applications, ['finding_id','dataset','source_id','input_row','action','reason','output_status',
               'evidence_status','observed_on','snapshot_relation','evidence_source','evidence_sha256','locator','notes'])]
    for filename, records, columns in tables:
        write_csv(report_dir / filename, records, columns)
    return {filename: sha256(report_dir / filename) for filename, _, _ in tables}


def handoff_markdown(report):
    lines = ['# Hồ sơ bàn giao Member 3', '',
             f"Dataset version: **{report['policy']['dataset_version']}**; schema: {report['schema_version']}; rules: {report['rules_version']}.",
             f"Manifest SHA256: `{report['release_manifest_sha256']}`.", '',
             '## Dữ liệu bàn giao', '', '| Dataset | Raw | Accepted | Review | Excluded | SHA256 clean |',
             '|---|---:|---:|---:|---:|---|']
    for name in ['housing', 'salary']:
        counts = report[name]['status_counts']
        lines.append(f"| {name} | {report[name]['before']['rows']:,} | {counts.get('accepted',0):,} | {counts.get('review',0):,} | {counts.get('excluded',0):,} | `{report['output_sha256'][name+'_clean.csv']}` |")
    findings = report['qa_findings']['applied']
    lines += ['', '## Trạng thái nghiệm thu', '',
              '- Validation CSV đã đạt; raw bất biến và metadata phiên bản được kiểm tra khi xuất. Kết quả chạy unittest được ghi riêng, không suy từ việc chạy pipeline.',
              f"- Có {len(findings)} finding QA đã áp dụng; {sum(f['review_status']=='provisional' for f in findings)} còn provisional. Log: qa_application_log.csv. Không coi là đã kiểm chứng đủ 66 mẫu H1 hoặc có QA salary hoàn tất.",
              '- Đây là bản bàn giao kỹ thuật có giới hạn QA, không chứng nhận mọi tin đăng đúng thực tế hoặc đại diện thị trường.',
              '- Việc M4/M5/M6 nhận và sử dụng phiên bản này còn cần người nhận xác nhận; không tự ghi là đã tích hợp.', '',
              '## Hợp đồng cho người nhận', '',
              '- M4: dùng hai clean CSV và manifest đi cùng; chạy lại EDA và cập nhật toàn bộ số liệu/hình theo hash mới.',
              '- M5: dùng duplicate_group_id để kiểm soát chia tập, không làm feature. Không đưa giá/m² từ target, trường chứa giá hoặc cờ QA vào features. Lưu ID/group của các tập và kiểm tra không giao nhau.',
              '- M6: lương quảng cáo không phải net salary; ngoại tệ/kỳ lương khác chưa có cơ sở quy đổi phải đọc đúng cờ. Người dùng nhập tài chính và giả định có nguồn riêng.',
              '- Housing review/excluded nằm trong reports/audit; không âm thầm đưa vào clean. Nhãn nguồn địa danh được giữ, không remap địa giới.', '',
              '## Tái tạo và kiểm tra', '',
              'Chạy theo README: unittest của Member 3 → run_pipeline → validate_data. Reports được tạo lại và Git bỏ qua; không sửa queue tự sinh để lưu kết quả kiểm chứng.',
              'Manifest, raw, code, config/quality_policy.json, config/qa_findings.json, dictionary và hai clean CSV đi cùng một phiên bản. Thay input/code/policy/QA của bản đã chốt phải tăng dataset_version.','']
    return '\n'.join(lines)


def qa_queue(housing, salary, policy, report_dir):
    queue = []
    for dataset, rows, id_key in [('housing', housing, 'listing_id'), ('salary', salary, 'job_id')]:
        rng = random.Random(policy['random_seed'])
        strata = defaultdict(list)
        for row in rows:
            stratum = row['primary_reason']
            if dataset == 'salary' and row.get('needs_review') and row['status'] == 'accepted':
                stratum = 'retained_warning:' + row['review_flags'].split(';')[0]
            strata[stratum].append(row)
        chosen = []
        for key in sorted(strata):
            chosen.append((rng.choice(strata[key]), 'reason:' + key))
        # Policy sample size is a minimum when there are more reason strata.
        identifiers = {r['input_row'] for r, _ in chosen}
        pool = [r for r in rows if r['input_row'] not in identifiers]
        chosen += [(r, 'seeded_random') for r in rng.sample(pool, min(len(pool), max(0, policy['manual_qa_sample_per_dataset'] - len(chosen))))]
        for row, sampling in chosen:
            queue.append({'dataset': dataset, 'input_row': row['input_row'], 'record_id': row['record_id'],
                          'source_id': row[id_key], 'source_url': row['source_url'],
                          'sampling_basis': sampling, 'status': row['status'], 'reason_codes': row['reason_codes'],
                          'title': row.get('title', row.get('job_title')), 'review_status': 'pending',
                          'evidence_scope': '', 'reviewer': '', 'checked_at': '', 'notes': ''})
    fields = ['dataset', 'input_row', 'record_id', 'source_id', 'source_url', 'sampling_basis',
              'status', 'reason_codes', 'title', 'review_status', 'evidence_scope', 'reviewer', 'checked_at', 'notes']
    write_csv(report_dir / 'manual_qa_queue.csv', queue, fields)
    return {'housing': sum(r['dataset'] == 'housing' for r in queue),
            'salary': sum(r['dataset'] == 'salary' for r in queue), 'review_status': 'pending',
            'note': 'Sampling is not manual verification. Complete source checks in a separate reviewed copy; generated queue is replaced on rerun.'}


def markdown(report):
    lines = ['# Báo cáo chất lượng và tích hợp dữ liệu', '',
             'Phạm vi: snapshot housing và jobs được cung cấp. Pipeline này chưa tích hợp bảng vay, thuê nhà hoặc giả định tài chính; nguồn vay M2 bàn giao riêng không phải dữ liệu trong hai clean CSV.', '',
             'Kết quả là kiểm tra tự động trên snapshot; chưa xác nhận tin đăng ngoài đời, tính đại diện thị trường hoặc hoàn tất QA thủ công tại nguồn.', '',
             f"Dataset version: {report['policy']['dataset_version']}; schema: {report['schema_version']}; rules: {report['rules_version']}.", '',
             '## Đối soát số dòng', '',
             '| Dataset | Raw | Accepted | Review | Excluded | Tỷ lệ accepted |',
             '|---|---:|---:|---:|---:|---:|']
    for name in ['housing', 'salary']:
        part = report[name]
        counts = part['status_counts']
        total = part['before']['rows']
        accepted = counts.get('accepted', 0)
        lines.append(f"| {name} | {total:,} | {accepted:,} | {counts.get('review', 0):,} | {counts.get('excluded', 0):,} | {accepted / total:.2%} |" if total else f'| {name} | 0 | 0 | 0 | 0 | n/a |')
    lines += ['', 'Mỗi dòng raw xuất hiện đúng một lần trong annotated. Clean chỉ gồm accepted; withheld gồm review và excluded. Primary reason không chồng lấn; quality flags có thể chồng lấn.', '',
              '## Chính sách', '',
              '- Salary v2 chỉ loại dòng có is_hanoi=false hoặc không có nhãn lương số. Nhãn 0, ngoại tệ, giờ/ngày hoặc chưa parse được vẫn được giữ có cờ.',
              '- Giữ mọi mức kinh nghiệm. is_entry_level/is_initial_year_reference chỉ là nhãn tham chiếu 0–12 tháng, không phải bộ lọc.',
              '- Địa điểm chưa rõ được giữ kèm unknown_location. Chỉ is_hanoi=true mới xác nhận nhãn nguồn có Hà Nội. Không coi toàn bộ salary_clean là đã xác nhận ở Hà Nội.',
              '- USD, ngày/giờ vẫn ở salary_clean, giữ nguyên currency/period; các cột VND/tháng trống khi chưa có cơ sở quy đổi. Lương năm VND chia 12.',
              '- Kỳ tháng không ghi trên nguồn được giả định theo cấu hình và có cột salary_period_basis. Midpoint chỉ tạo khi đủ hai cận; không phải lương thực nhận.',
              '- Missing đặc trưng được giữ thiếu. Không điền giá/lương không quan sát được.',
              '- Giá/m² ngoài [10, 500] triệu hoặc diện tích >500 m² chuyển review, không bị xác nhận là sai. Đây là ngưỡng QA do module đề xuất, không phải chân lý thị trường.',
              '- D1 phân biệt tổng giá với đơn giá, trả trước, giảm giá và tiền thuê. Chỉ hạ cảnh báo multi-unit của crawler khi có tổng giá tiêu đề phù hợp card; cờ gốc vẫn nằm trong quality_flags_raw.',
              '- Giá từ/7xtr/6,x tỷ chưa xác minh giữ review. Giá dấu phẩy 5,650 tỷ được đọc theo quy ước thẻ; dấu chấm ba số lẻ chỉ giải quyết khi card đối chiếu được. Đơn giá tiêu đề lệch hơn 2% chuyển review.',
              '- Housing nghi trùng/mâu thuẫn chuyển review. Salary giữ cả dòng có cảnh báo và exact duplicate, chỉ gắn needs_review/review_flags. Không dùng QA warnings làm bộ lọc salary.',
              '- Tên địa danh chỉ chuẩn hóa biểu diễn, không quy đổi địa giới. Industry chưa quan sát = unknown; occupation_group chỉ là gợi ý từ từ khóa chức danh.', '',
              '## Kết quả theo dataset']
    for name in ['housing', 'salary']:
        p = report[name]
        fields = (['price_vnd','area_m2','bedrooms','bathrooms','project_name','detail_text'] if name == 'housing' else
                  ['location','experience','salary_text','is_hanoi','salary_min_vnd_month','salary_max_vnd_month','salary_avg_vnd_month'])
        lines += ['', '### Missingness trước/sau: ' + name, '',
                  '| Trường | Raw: thiếu / tỷ lệ | Annotated: thiếu / tỷ lệ | Clean: thiếu / tỷ lệ |', '|---|---:|---:|---:|']
        def missing_cell(profile, key):
            if key not in profile['missing']:
                return '—'
            count, total = profile['missing'][key], profile['rows']
            return f'{count:,} / {count / total:.2%}' if total else '0 / n/a'
        lines += ['| ' + field + ' | ' + ' | '.join(missing_cell(p[stage], field) for stage in ['before','after_all','after_accepted']) + ' |'
                  for field in fields]
        if name == 'salary':
            unknown = p['after_accepted']['unknown']
            lines += ['', f"Trong salary clean: industry=unknown {unknown.get('industry', 0):,}; salary_tax_basis=unknown {unknown.get('salary_tax_basis', 0):,}. Unknown là nhãn thiếu bằng chứng, khác ô trống."]
        lines += ['', '### ' + name, '', '| Primary reason | Số dòng |', '|---|---:|']
        lines += [f'| {key} | {count:,} |' for key, count in sorted(p['primary_reasons'].items(), key=lambda x: (-x[1], x[0]))]
        lines += ['', 'Cờ chất lượng dưới đây có thể chồng lấn:', '', '| Flag | Số dòng |', '|---|---:|']
        lines += [f'| {key} | {count:,} |' for key, count in sorted(p['flag_counts_overlapping'].items())]
        lines += ['', 'Missingness sau chuẩn hóa tính trên toàn bộ annotated:', '',
                  '| Trường | Số thiếu | Tỷ lệ thiếu |', '|---|---:|---:|']
        total = p['after_all']['rows']
        lines += [f'| {key} | {count:,} | {count / total:.2%} |' if total else f'| {key} | 0 | n/a |' for key, count in p['after_all']['missing'].items() if count]
        lines += ['', 'Giữ lại theo nhóm địa bàn/nguồn:', '', '| Nhóm | Raw | Accepted | Review | Excluded | Tỷ lệ giữ |', '|---|---:|---:|---:|---:|---:|']
        lines += [f"| {key} | {v['raw']:,} | {v['accepted']:,} | {v['review']:,} | {v['excluded']:,} | {v['retention_rate']:.2%} |" for key, v in p['coverage'].items()]
        if name == 'salary':
            lines += ['', 'Phạm vi địa điểm salary, tính trên raw trước lọc:', '',
                      '| Nhóm địa điểm | Raw | Accepted | Excluded |', '|---|---:|---:|---:|']
            lines += [f"| {key} | {v['raw']:,} | {v['accepted']:,} | {v['excluded']:,} |" for key, v in p['coverage_by_location'].items()]
    groups = report['housing']['duplicates']
    lines += ['', '## D2: nhóm nghi trùng và hợp đồng chia tập', '',
              '- Dùng duplicate_group_id hiện có cho M5, chỉ làm group chia tập, không làm feature hoặc ID căn vật lý.',
              '- Bắt buộc title/district/ward/area; bedrooms bổ trợ. Cùng ID/URL và signature tương thích được nối liên thông. Missing bedrooms không làm cầu nối giữa các giá trị phòng đã biết mâu thuẫn.',
              '- Mã nhóm tái lập, độc lập thứ tự dòng trên cùng membership; cần khóa phiên bản/hash trước khi M5 chia tập.', '',
              '| Chỉ tiêu | Giá trị |', '|---|---:|']
    lines += [f'| {key} | {groups[key]} |' for key in ['suspected_entity_groups', 'suspected_entity_rows',
              'split_group_count', 'max_split_group_rows', 'ambiguous_signature_blocks',
              'ambiguous_signature_rows', 'bridged_groups', 'incomplete_signature_rows'] if key in groups]
    funnel = report['salary']['selection_funnel']
    lines += ['', '## Funnel salary không cộng trùng', '',
              '| Bước | Số dòng |', '|---|---:|',
              f"| Raw | {funnel['raw']:,} |",
              f"| Loại xác định ngoài Hà Nội | {funnel['excluded_known_outside_hanoi']:,} |",
              f"| Loại thiếu nhãn lương sau bước địa điểm | {funnel['excluded_missing_salary_label_after_location']:,} |",
              f"| Giữ lại | {funnel['retained']:,} |", '',
              'Salary accepted nghĩa là được giữ theo đúng hai tiêu chí, không phải mọi cảnh báo đã được giải quyết.', '',
              f"- Địa điểm trong tập giữ lại: {report['salary']['retained_location']}.",
              f"- Tiền tệ trong tập giữ lại: {report['salary']['retained_currency']}.",
              f"- Kỳ lương trong tập giữ lại: {report['salary']['retained_period']}.",
              f"- Dòng giữ lại có needs_review: {report['salary']['retained_needs_review']:,}.",
              f"- Dòng giữ lại có tham chiếu năm đầu: {report['salary']['retained_initial_year_reference']:,}.", '',
              '| Kinh nghiệm nguồn ghi trong tập giữ | Số dòng |', '|---|---:|']
    lines += [f'| {key} | {value:,} |' for key, value in sorted(report['salary']['retained_experience'].items())]
    lines += ['', '## Tích hợp detail', '',
              f"Ghép {report['housing']['detail_integration']['joined_ids']} ID detail; số dòng housing trước/sau không đổi. Chỉ điền phòng thiếu từ detail khi có giá trị; mâu thuẫn card/detail chuyển review. Không có timestamp riêng của detail trong snapshot."]
    findings = report.get('qa_findings', {})
    lines += ['', '## Bằng chứng QA đã áp dụng', '',
              f"- Rules version: {report.get('rules_version')}; schema vẫn {report['schema_version']}.",
              f"- Findings version: {findings.get('version')}; SHA256: {findings.get('sha256')}.",
              '- Chỉ áp dụng hold/annotate có ID và ràng buộc raw hash. Kết luận provisional không tự chuyển accepted hoặc ghi đè số liệu lịch sử.',
              '- Không nhận hoặc giả tạo kết quả kiểm chứng salary khi chưa có bảng nguồn.', '',
              '| Dataset | ID | Action | Reason | Ngày quan sát | Trạng thái bằng chứng | Nguồn |',
              '|---|---|---|---|---|---|---|']
    lines += [f"| {f['dataset']} | {f['source_id']} | {f['action']} | {f['reason']} | {f['observed_on']} | {f['review_status']} | {f['evidence_source']}: {f['locator']} |"
              for f in findings.get('applied', [])]
    lines += ['', '## Kiểm tra và giới hạn bàn giao', '',
              '- data/processed/dataset_manifest.json đi cùng hai clean CSV: hash, version, schema, code/policy/QA và hợp đồng M4/M5/M6. Source QA vẫn có giới hạn; đây không phải xác nhận hoàn tất kiểm chứng nguồn.',
              '- quality_by_reason.csv và quality_by_region.csv đối soát trạng thái/lý do theo mẫu số raw; excluded là kết quả policy, không đồng nghĩa mọi dòng đều sai thực tế.',
              '- qa_application_log.csv chỉ ghi các finding thật sự áp dụng, không tự chuyển queue pending thành đã kiểm chứng.',
              f"- Validation file đã xuất: {'PASS' if report['validation']['passed'] else 'FAIL'}.",
              f"- Queue kiểm tra mẫu: housing {report['manual_qa']['housing']} dòng, salary {report['manual_qa']['salary']} dòng; trạng thái pending.",
              '- Industry thực, base/total và net/gross chưa được nguồn cung cấp đầy đủ; không suy diễn thành sự thật.',
              '- Dữ liệu chỉ có một nguồn cho mỗi nhánh và khoảng thời gian ngắn. Không suy ra tăng trưởng từ snapshot này.',
              '- Bàn giao kỹ thuật có thể thực hiện cùng các giới hạn và queue; nghiệm thu chất lượng thực tế còn phụ thuộc kiểm tra nguồn của người thu thập.',
              '- Chi tiết hash input, policy/code và output nằm trong quality_report.json. Báo cáo số đếm và missingness trước/sau đầy đủ nằm trong JSON.', '']
    return '\n'.join(lines)

