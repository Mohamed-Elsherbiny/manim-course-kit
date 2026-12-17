<?php
// Only run against the temporary Moodle installation created by the CI workflow.
define('CLI_SCRIPT', true);
if (getenv('GITHUB_ACTIONS') !== 'true' || !getenv('RUNNER_TEMP')) {
    exit(1);
}
require getenv('RUNNER_TEMP') . '/moodle/config.php';
require_once $CFG->dirroot . '/course/lib.php';
require_once $CFG->dirroot . '/course/modlib.php';
require_once $CFG->dirroot . '/mod/resource/lib.php';
if ($CFG->dbname !== 'kit_moodle_test' || $CFG->wwwroot !== 'http://localhost:8090') {
    exit(1);
}
\core\session\manager::set_user(get_admin());
$course = create_course((object)['category'=>1, 'fullname'=>'Kit test', 'shortname'=>'KIT']);
$draft = file_get_unused_draft_itemid();
$usercontext = context_user::instance($USER->id);
$packer = get_file_packer('application/zip');
$packer->extract_to_storage($argv[1], $usercontext->id, 'user', 'draft', $draft, '/');
$fs = get_file_storage();
$main = $fs->get_file($usercontext->id, 'user', 'draft', $draft, '/', 'index.html');
$main->set_sortorder(1);
$module = add_moduleinfo((object)[
    'modulename'=>'resource', 'module'=>$DB->get_field('modules','id',['name'=>'resource'],MUST_EXIST),
    'course'=>$course->id, 'section'=>0, 'visible'=>1, 'name'=>'Packaged lesson',
    'intro'=>'', 'introformat'=>FORMAT_HTML, 'files'=>$draft,
    'display'=>0, 'printintro'=>0, 'showdescription'=>0, 'filterfiles'=>0,
], $course);
$context = context_module::instance($module->coursemodule);
$files = $fs->get_area_files($context->id, 'mod_resource', 'content', 0, 'sortorder DESC, id ASC', false);
if (count($files) !== 4 || reset($files)->get_filename() !== 'index.html') {
    throw new Exception('Main file or attachment count incorrect');
}
$get = function($name) use($fs, $context) {
    return $fs->get_file($context->id, 'mod_resource', 'content', 0, '/', $name)->get_content();
};
$index = $get('index.html');
$hashes = json_decode($get('checksums.json'), true, flags: JSON_THROW_ON_ERROR);
foreach (['lesson.mp4','captions.vtt'] as $name) {
    if (!str_contains($index, 'src="'.$name.'"') || hash('sha256', $get($name)) !== $hashes[$name]) {
        throw new Exception('Broken link or modified attachment');
    }
}
echo "Moodle File resource imported with index.html, matching MP4 and WebVTT digests.\n";
